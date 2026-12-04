"""MATPOWER 8.1 power flow and optimal power flow in Python, API-compatible with PYPOWER

Syntax
------

    pypower8 COMMAND [CASE] [-O NAME=VALUE ...] [-o FILE] [-s FILE] [-q] [-d] [-w]

Positional arguments
--------------------

  - `COMMAND`: `pf` (AC power flow), `dcpf` (DC power flow), `opf` (AC
    optimal power flow), or `dcopf` (DC optimal power flow)

  - `CASE`: a case file (`.py`, `.m`, `.m.gz`, or `.mat`) or the name of a
    case bundled with pypower8, e.g. `case118` (default `case9`)

Optional arguments
------------------

  - `-d|--debug`: enable debug logging and traceback on exceptions

  - `-h|--help`: show this help message and exit

  - `-O|--option NAME=VALUE`: set a `ppoption` value, e.g. `PF_ALG=FDXB`
    (may be repeated)

  - `-o|--output FILE`: also write the printed report to `FILE`

  - `-q|--quiet`: print a one-line summary instead of the full report

  - `-s|--save FILE`: save the solved case to `FILE`

  - `--version`: show the package version and exit

  - `-w|--warning`: enable warning messages from python

The exit code is 0 when the solver converges, 2 when it does not, and 1 on
an error.

Description
-----------

pypower8 is a Python port of the MATPOWER 8.1 legacy core (power flow and
optimal power flow) with the module names, function signatures, case
format, options, and result dicts of PYPOWER 5.1.16. Code written for
PYPOWER, including the copy vendored in `arras` as `arras._pypower`, runs
unchanged after replacing the import prefix:

    from pypower8.runpf import runpf
    from pypower8.runopf import runopf
    from pypower8.ppoption import ppoption
    from pypower8.case14 import case14

    results, success = runpf(case14(), ppoption(VERBOSE=0, OUT_ALL=0))
    results = runopf(case14(), ppoption(VERBOSE=0, OUT_ALL=0))

Given a case dict (or file) and options, the solvers return results that
are expected to satisfy:

  1. **MATPOWER 8.1 results.** Bus voltages, generator dispatch, branch
     flows, prices, and objective values agree with MATPOWER 8.1 (legacy
     core) on the MATPOWER test cases. `pypower8/_validate/README.md`
     records the comparison: 108 of 108 runs on 14 cases from 4 to 2383
     buses agree; on two DC OPF cases with non-unique optima the objective
     and prices agree and the dispatch differs.

  2. **PYPOWER compatibility.** Every module and function of
     `arras._pypower` exists with a signature that accepts the same calls;
     the result dicts have every PYPOWER key (`pypower8/_test/test_compat.py`).

  3. **Same answer, less time.** On cases PYPOWER solves, pypower8 returns
     the same solution (bus voltage magnitudes within 1e-9 p.u.) with the
     same iteration counts, in less time (`pypower8/_validate/README.md`
     has the timings).

Algorithms (`PF_ALG`, as numbers or MATPOWER names):

  - `1` or `NR`: Newton's method, power balance, polar voltages (default).
    `NR-SP`, `NR-SC`, `NR-SH`, `NR-IP`, `NR-IC`, `NR-IH` select power (S)
    or current (I) balance with polar (P), cartesian (C), or hybrid (H)
    voltages, as do `PF_CURRENT_BALANCE` and `PF_V_CARTESIAN`.
  - `2` or `FDXB`, `3` or `FDBX`: fast-decoupled methods.
  - `4` or `GS`: Gauss-Seidel.
  - `5` or `ZG`: implicit Z-bus Gauss.
  - `PF_DC=True`: DC power flow and DC OPF.

The AC OPF uses MIPS 1.5 (`pips`) with the MATPOWER 8.1 starting point,
step control (`MIPS_STEP_CONTROL`), voltage setpoint options
(`OPF_USE_VG`), branch limits on apparent power, real power, current, or
squared real power (`OPF_FLOW_LIM` 0 to 3, or MATPOWER's `'S'`, `'P'`,
`'I'`, `'2'`), piecewise linear and polynomial costs, and
user-defined linear constraints and costs (`A`, `l`, `u`, `N`, `fparm`,
`H`, `Cw`). Constant impedance and current loads use the MATPOWER 8.1
system-wide ZIP load options `EXP_SYS_WIDE_ZIP_LOADS_PW` and `_QW`.

DC lines (`dcline` and `dclinecost` case fields, columns in
`pypower8.idx_dcline`) are modeled by the MATPOWER 8.1 DC line extension:
`pypower8.toggle_dcline.toggle_dcline(ppc, 'on')` registers userfcn
callbacks (`pypower8.add_userfcn`) that represent each in-service DC line as
two linked dummy generators in `runpf`, `rundcpf`, `runopf`, and
`rundcopf`, and store the flows and multipliers in `results['dcline']`.

Changes from PYPOWER 5.1.16 that can change results:

  - Integer case arrays are converted to float when loaded (PYPOWER
    truncated computed values written back into integer arrays).
  - Q limit enforcement keeps generators at buses converted to PQ in
    service, as MATPOWER 8.1 does.
  - The DC OPF sets bus voltage magnitudes to 1 p.u., as MATPOWER 8.1 does.
  - The AC OPF starts from the MATPOWER 8.1 initial point.
  - User cost parameters `fparm` (dead zones, quadratic terms) and sparse
    `A` and `N` matrices with reordered generators are applied; PYPOWER
    dropped them.
  - `loadcase` applies the unit conversions that some MATPOWER 8.1 data
    files make after their matrices (kW to MW and ohms to per unit in
    `case33bw`, `case69`, `case85` and other distribution cases).
  - `OPF_FLOW_LIM` 1 (`'P'`) limits the signed real power at each end of a
    branch, `Pf <= RATE_A` and `Pt <= RATE_A`, as MATPOWER 8.1 does, so only
    the end where the flow leaves the branch toward its limit binds.
    PYPOWER limited `Pf^2` and `Pt^2`, which binds both ends of a lossless
    branch at once; that limit is now `OPF_FLOW_LIM` 3 (`'2'`).
  - The DC line extension (`toggle_dcline`) follows MATPOWER 8.1: it keeps
    `Qg` costs aligned when DC lines are added, pads `dclinecost` columns,
    expands user `A` and `N` matrices for the dummy generators, warns when a
    loss can be negative within the flow limits, and accepts `'status'`.
    PYPOWER 5.1.16 failed on `dclinecost` with more columns than `gencost`
    and on out-of-service DC lines after an OPF.
  - `add_userfcn` raises `ValueError` for an unknown stage or a callback
    that is already registered, as MATPOWER 8.1 does; PYPOWER printed a
    message and registered it again. `remove_userfcn` does nothing when the
    callback is not registered.

What is not promised
--------------------

  - Continuation power flow, unit decommitment (`uopf`), the MP-Core
    framework (MATPOWER `run_pf`, `run_opf`), and the MOST and SDP
    extensions are not ported.
  - The AC OPF supports only the polar power balance formulation
    (MATPOWER `opf.current_balance` and `opf.v_cartesian` are 0).
  - The optional external solvers (IPOPT, CPLEX, MOSEK, Gurobi) are called
    through the PYPOWER 5.1 interfaces, which are not tested.
  - MATPOWER 8.1 runs the MP-Core framework by default. Its results differ
    from the legacy core, which pypower8 ports, in small ways (e.g. MP-Core
    sets `Qg` to 0 in DC models and its OPF iteration counts can differ).

Data
----

Cases use the MATPOWER/PYPOWER case format (see `pypower8.caseformat`):
`bus`, `gen`, `branch`, `gencost` arrays with the column indexes of
`pypower8.idx_bus`, `pypower8.idx_gen`, `pypower8.idx_brch`, and
`pypower8.idx_cost`. Powers are in MW and MVAr, voltage magnitudes in p.u.,
angles in degrees, prices in $/MWh.

```mermaid
flowchart LR
    case[(case dict or file)] --> loadcase --> ext2int
    ext2int --> runpf[runpf: NR / FD / GS / ZG / DC]
    ext2int --> opf[opf: MIPS AC / DC]
    runpf --> int2ext --> results[results dict]
    opf --> int2ext
```

Citation
--------

To cite this package use the following, and cite MATPOWER as its authors
request:

  - Chassin, David P., "MATPOWER 8.1 power flow and optimal power flow in
    Python, API-compatible with PYPOWER" (2026). URL:
    https://www.eudoxys.com/pypower8.

  - R. D. Zimmerman, C. E. Murillo-Sanchez, and R. J. Thomas, "MATPOWER:
    Steady-State Operations, Planning and Analysis Tools for Power Systems
    Research and Education," IEEE Transactions on Power Systems, vol. 26,
    no. 1, pp. 12-19, Feb. 2011.
"""

try:
    import importlib.metadata
    __version__ = importlib.metadata.version("pypower8")
except Exception: # pylint: disable=broad-exception-caught
    __version__ = "dev"

# The solvers live in modules of the same name (pypower8.runpf.runpf, ...),
# as in PYPOWER. They are not re-exported here: binding the function to the
# package attribute would hide the module from `import pypower8.runpf as m`.
from pypower8.cli import main
