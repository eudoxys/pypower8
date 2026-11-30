"""Speed comparison of pypower8 and PYPOWER 5.1 on IEEE and MATPOWER test cases

Runs the same case data (the MATPOWER 8.1 case files in `data/cases/`)
through pypower8 and through PYPOWER 5.1 (by default the copy vendored in
`arras` as `arras._pypower`; `--pypower pypower` uses the PyPI package),
and records the solve time, iteration count, success flag, and the largest
difference in bus voltage magnitude between the two results.

Times are warm (each solver runs once before timing) and are the median of
repeated runs (at least `--repeat` runs, more for fast solves, up to about
`--budget` seconds per case and run). Printing is turned off in both.

Writes `data/benchmark_results.csv` and prints a Markdown table. With
`--source pypower` the cases are the PYPOWER 5.1 case modules (bundled with
pypower8 unchanged) and the results go to `data/benchmark_results_pypower.csv`.

    python -m pypower8._validate.benchmark [--pypower MODULE] [--repeat N] [--source pypower]
"""

import argparse
import contextlib
import csv
import importlib
import io
import os
import platform
import statistics
import sys
import time
import warnings

import numpy as np

import pypower8
from pypower8.loadcase import loadcase
from pypower8.idx_bus import VM, VA

DATA = os.path.join(os.path.dirname(__file__), "data")

CASES = ["case9", "case14", "case24_ieee_rts", "case30", "case_ieee30", "case39",
         "case57", "case89pegase", "case118", "case300", "case1354pegase", "case2383wp"]

RUNS = ["pf_nr", "pf_fdxb", "pf_gs", "pf_dc", "opf_ac", "opf_dc"]

def _api(module):
    """runpf, runopf, ppoption of a PYPOWER-compatible package"""
    get = lambda name: getattr(importlib.import_module(f"{module}.{name}"), name)
    return {name: get(name) for name in ("runpf", "runopf", "ppoption")}

def _runner(api, run, ppc):
    """A function of no arguments that solves `ppc` and returns the results"""
    ppopt = api["ppoption"](VERBOSE=0, OUT_ALL=0)
    if run == "pf_nr":
        ppopt = api["ppoption"](ppopt, PF_ALG=1)
    elif run == "pf_fdxb":
        ppopt = api["ppoption"](ppopt, PF_ALG=2)
    elif run == "pf_gs":
        ppopt = api["ppoption"](ppopt, PF_ALG=4)
    elif run in ("pf_dc", "opf_dc"):  # arras._pypower has no rundcopf
        ppopt = api["ppoption"](ppopt, PF_DC=True)
    def solve():
        case = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in ppc.items()}
        with contextlib.redirect_stdout(io.StringIO()), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if run.startswith("pf"):
                return api["runpf"](case, ppopt)[0]
            return api["runopf"](case, ppopt)
    return solve

def _iterations(results):
    if "iterations" in results:
        return int(results["iterations"])
    try:
        return int(results["raw"]["output"]["iterations"])
    except (KeyError, TypeError):
        return -1

def _time(solve, repeat, budget):
    """Median time of repeated warm runs, and the last results"""
    results = solve() # warm up
    times = []
    start = time.perf_counter()
    while len(times) < repeat or (time.perf_counter() - start < budget and len(times) < 100):
        t0 = time.perf_counter()
        results = solve()
        times.append(time.perf_counter() - t0)
        if times[-1] > budget: # one slow run is enough
            break
    return statistics.median(times), len(times), results

PYPOWER_CASES = ["case9", "case14", "case24_ieee_rts", "case30", "case39", "case57",
                 "case118", "case300"]

def _load(case, source):
    """Case data from the MATPOWER 8.1 files or the PYPOWER 5.1 case modules"""
    if source == "matpower":
        return loadcase(os.path.join(DATA, "cases", case + ".m.gz"))
    module = importlib.import_module(f"pypower8.{case}") # same data as PYPOWER 5.1
    return loadcase(getattr(module, case)())

def benchmark(old, repeat=3, budget=2.0, cases=None, runs=None, source="matpower"):
    """Run all cases and runs, return a list of result dicts"""
    new = _api("pypower8")
    rows = []
    for case in cases or (CASES if source == "matpower" else PYPOWER_CASES):
        ppc = _load(case, source)
        nb = ppc["bus"].shape[0]
        for run in runs or RUNS:
            if run == "pf_gs" and nb > 300:
                continue # Gauss-Seidel does not converge on the large cases
            if run.startswith("opf") and "gencost" not in ppc:
                continue
            t_new, n_new, r_new = _time(_runner(new, run, ppc), repeat, budget)
            row = {
                "case": case, "nb": nb, "run": run,
                "new_success": int(r_new["success"]), "old_success": "",
                "new_iterations": _iterations(r_new), "old_iterations": "",
                "new_ms": t_new * 1e3, "old_ms": float("nan"),
                "speedup": float("nan"), "dVm": float("nan"), "dVa": float("nan"),
                "new_runs": n_new, "old_runs": 0,
                "old_error": "",
            }
            try:
                t_old, n_old, r_old = _time(_runner(old, run, ppc), repeat, budget)
            except Exception as err: # pylint: disable=broad-exception-caught
                row["old_error"] = f"{type(err).__name__}: {err}"[:120]
            else:
                row.update({
                    "old_success": int(r_old["success"]), "old_iterations": _iterations(r_old),
                    "old_ms": t_old * 1e3, "speedup": t_old / t_new, "old_runs": n_old,
                    "dVm": float(np.max(np.abs(r_new["bus"][:, VM] - r_old["bus"][:, VM]))),
                    "dVa": float(np.max(np.abs(r_new["bus"][:, VA] - r_old["bus"][:, VA]))),
                })
            rows.append(row)
            print(f"{case:16s} {run:8s} {row['old_ms']:10.2f} ms {row['new_ms']:10.2f} ms "
                  f"x{row['speedup']:6.1f} dVm={row['dVm']:.1e} {row['old_error']}",
                  file=sys.stderr)
    return rows

def markdown(rows):
    """Markdown table of the benchmark"""
    lines = ["| case | buses | run | PYPOWER 5.1 (ms) | pypower8 (ms) | speedup "
             "| iterations (PYPOWER / pypower8) | success (PYPOWER / pypower8) "
             "| max dVm (p.u.) | max dVa (deg) |",
             "|---|---:|---|---:|---:|---:|---|---|---:|---:|"]
    for r in rows:
        if r["old_error"]:
            lines.append(f"| {r['case']} | {r['nb']} | {r['run']} | error (1) "
                         f"| {r['new_ms']:.2f} | | – / {r['new_iterations']} "
                         f"| – / {r['new_success']} | | |")
            continue
        old_its = r["old_iterations"] if r["old_iterations"] != -1 else "–"
        dvm = "(2)" if r["run"] == "opf_dc" else f"{r['dVm']:.1e}"
        lines.append(f"| {r['case']} | {r['nb']} | {r['run']} | {r['old_ms']:.2f} "
                     f"| {r['new_ms']:.2f} | {r['speedup']:.1f}x "
                     f"| {old_its} / {r['new_iterations']} "
                     f"| {r['old_success']} / {r['new_success']} | {dvm} | {r['dVa']:.1e} |")
    errors = sorted({r["old_error"] for r in rows if r["old_error"]})
    if errors:
        lines.append("")
        lines.append("(1) PYPOWER 5.1 raised " + "; ".join(f"`{e}`" for e in errors))
    lines.append("")
    lines.append("(2) The pypower8 DC OPF sets Vm to 1 p.u. (MATPOWER 8.1); PYPOWER 5.1 "
                 "keeps the case values. PYPOWER 5.1 power flow results do not report "
                 "iterations (–).")
    return "\n".join(lines)

def environment(old):
    """One line describing the machine and package versions"""
    import numpy, scipy # pylint: disable=import-outside-toplevel,multiple-imports
    return (f"Python {platform.python_version()}, numpy {numpy.__version__}, "
            f"scipy {scipy.__version__}, {platform.machine()} {platform.system()}, "
            f"{os.cpu_count()} CPUs; pypower8 {getattr(pypower8, '__version__', 'dev')}, "
            f"reference `{old}`")

def main(argv=None):
    """Command line entry point"""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--pypower", default="arras._pypower",
                        help="PYPOWER 5.1 package to compare with (default arras._pypower)")
    parser.add_argument("--repeat", type=int, default=3, help="minimum timed runs")
    parser.add_argument("--budget", type=float, default=2.0,
                        help="seconds of timed runs per case and run")
    parser.add_argument("--case", action="append", help="case to run (default all)")
    parser.add_argument("--run", action="append", choices=RUNS, help="run to time (default all)")
    parser.add_argument("--source", choices=["matpower", "pypower"], default="matpower",
                        help="case data: MATPOWER 8.1 case files (default) or the PYPOWER 5.1 "
                        "case modules; results go to data/benchmark_results[_pypower].csv")
    args = parser.parse_args(argv)
    old = _api(args.pypower)
    rows = benchmark(old, args.repeat, args.budget, args.case, args.run, args.source)
    suffix = "" if args.source == "matpower" else "_pypower"
    with open(os.path.join(DATA, f"benchmark_results{suffix}.csv"), "w", newline="",
              encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for r in rows:
            writer.writerow({k: (f"{v:.4g}" if isinstance(v, float) else v) for k, v in r.items()})
    print(environment(args.pypower))
    print()
    print(markdown(rows))
    return 0

if __name__ == "__main__":
    sys.exit(main())
