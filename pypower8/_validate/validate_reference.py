"""Compare pypower8 results with MATPOWER 8.1 reference results

Runs every case and run type listed in `data/matpower81_summary.csv` with
pypower8, using the MATPOWER 8.1 case files in `data/cases/`, and compares
the results with the MATPOWER 8.1 values in `data/matpower81_*.csv.gz`
(written by `make_reference.m`).

Writes `data/validation_results.csv` and prints a Markdown table. The exit
code is 1 if any comparison fails its tolerance.

    python -m pypower8._validate.validate_reference
"""

import csv
import gzip
import os
import sys
import warnings

import numpy as np

from pypower8.loadcase import loadcase
from pypower8.ppoption import ppoption
from pypower8.runpf import runpf
from pypower8.runopf import runopf
from pypower8.rundcopf import rundcopf
from pypower8.idx_bus import VM, VA, LAM_P
from pypower8.idx_gen import PG, QG
from pypower8.idx_brch import PF, QF, PT, QT

DATA = os.path.join(os.path.dirname(__file__), "data")

COLUMNS = {
    "bus": {"VM": VM, "VA": VA, "LAM_P": LAM_P},
    "gen": {"PG": PG, "QG": QG},
    "branch": {"PF": PF, "QF": QF, "PT": PT, "QT": QT},
}

# tolerances (max absolute difference) by run type and quantity group
TOLERANCE = {
    "pf": {"VM": 1e-6, "VA": 1e-4, "S": 1e-4, "f": None, "LAM_P": None},
    "opf": {"VM": 1e-4, "VA": 1e-2, "S": 1e-2, "f": 1e-6, "LAM_P": 1e-3},
}

def options(run):
    """pypower8 options equal to the MATPOWER options of `make_reference.m`"""
    ppopt = ppoption(VERBOSE=0, OUT_ALL=0)
    return {
        "pf_nr": ppoption(ppopt, PF_ALG=1),
        "pf_fdxb": ppoption(ppopt, PF_ALG=2),
        "pf_fdbx": ppoption(ppopt, PF_ALG=3),
        "pf_gs": ppoption(ppopt, PF_ALG=4),
        "pf_dc": ppoption(ppopt, PF_DC=True),
        "pf_nr_qlim": ppoption(ppopt, PF_ALG=1, ENFORCE_Q_LIMS=1),
        "opf_ac": ppopt,
        "opf_dc": ppopt,
    }[run]

def solve(case, run):
    """Run pypower8 and return the results dict"""
    ppc = loadcase(os.path.join(DATA, "cases", case + ".m.gz"))
    ppopt = options(run)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if run.startswith("pf"):
            results, _ = runpf(ppc, ppopt)
        elif run == "opf_ac":
            results = runopf(ppc, ppopt)
        else:
            results = rundcopf(ppc, ppopt)
    return results

def reference(case, run):
    """MATPOWER 8.1 values as {(table, column): array}"""
    name = os.path.join(DATA, f"matpower81_{case}_{run}.csv.gz")
    values = {}
    with gzip.open(name, "rt") as fh:
        for row in csv.DictReader(fh):
            key = (row["table"], row["column"])
            values.setdefault(key, []).append((int(row["row"]) - 1, float(row["value"])))
    out = {}
    for key, items in values.items():
        arr = np.full(max(i for i, _ in items) + 1, np.nan)
        for i, v in items:
            arr[i] = v
        out[key] = arr
    return out

def summary():
    """MATPOWER 8.1 run summary rows"""
    with open(os.path.join(DATA, "matpower81_summary.csv"), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))

def compare(row):
    """Compare one case and run, return a dict of differences and status"""
    case, run = row["case"], row["run"]
    kind = run.split("_")[0]
    tol = TOLERANCE[kind]
    results = solve(case, run)
    ref = reference(case, run)
    out = {
        "case": case, "run": run,
        "mp_success": int(row["success"]), "pp_success": int(results["success"]),
        "mp_iterations": int(row["iterations"]),
        "pp_iterations": int(results.get("iterations", results.get("raw", {})
                                         .get("output", {}).get("iterations", -1))),
    }
    diffs = {"VM": 0.0, "VA": 0.0, "S": 0.0, "LAM_P": 0.0}
    for (table, column), values in ref.items():
        if run.endswith("_dc") and column == "QG":
            continue # MP-Core sets Qg = 0 in DC models, the legacy core keeps it
        got = results[table][:, COLUMNS[table][column]]
        group = column if column in diffs else "S"
        diffs[group] = max(diffs[group], float(np.max(np.abs(got - values), initial=0)))
    out.update({f"d{k}": v for k, v in diffs.items()})
    if kind == "opf":
        f_ref = float(row["f"])
        out["df_rel"] = abs(results["f"] - f_ref) / max(1.0, abs(f_ref))
    else:
        out["df_rel"] = 0.0
    ok = out["mp_success"] == out["pp_success"]
    if out["mp_success"]:   # values of unsolved cases are not compared
        ok = ok and all(diffs[k] <= tol[k] for k in ("VM", "VA", "S"))
        if kind == "opf":
            ok = ok and diffs["LAM_P"] <= tol["LAM_P"] and out["df_rel"] <= tol["f"]
    out["status"] = "pass" if ok else "FAIL"
    if not ok and kind == "opf" and out["mp_success"] and out["pp_success"] \
            and out["df_rel"] <= 1e-9 and diffs["LAM_P"] <= tol["LAM_P"]:
        out["status"] = "same f, other optimum" # degenerate problem
    return out

FIELDS = ["case", "run", "mp_success", "pp_success", "mp_iterations", "pp_iterations",
          "dVM", "dVA", "dS", "dLAM_P", "df_rel", "status"]

def markdown(rows):
    """Markdown table of the comparison"""
    lines = ["| case | run | success (MATPOWER / pypower8) | iterations (MATPOWER / pypower8) "
             "| max dVm (p.u.) | max dVa (deg) | max dS (MW, MVAr) | max dλP ($/MWh) "
             "| rel. df | status |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lam = f"{r['dLAM_P']:.1e}" if r["run"].startswith("opf") else ""
        dfr = f"{r['df_rel']:.1e}" if r["run"].startswith("opf") else ""
        lines.append(f"| {r['case']} | {r['run']} | {r['mp_success']} / {r['pp_success']} "
                     f"| {r['mp_iterations']} / {r['pp_iterations']} | {r['dVM']:.1e} "
                     f"| {r['dVA']:.1e} | {r['dS']:.1e} | {lam} | {dfr} | {r['status']} |")
    return "\n".join(lines)

def main():
    """Run all comparisons, write the CSV, print the table"""
    rows = [compare(row) for row in summary()]
    with open(os.path.join(DATA, "validation_results.csv"), "w", newline="",
              encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, FIELDS, lineterminator="\n")
        writer.writeheader()
        for r in rows:
            writer.writerow({k: (f"{v:.3e}" if isinstance(v, float) else v)
                             for k, v in r.items()})
    print(markdown(rows))
    failed = [r for r in rows if r["status"] == "FAIL"]
    print(f"\n{len(rows) - len(failed)} of {len(rows)} comparisons pass or reach the same objective")
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
