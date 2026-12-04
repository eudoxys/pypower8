# eudoxys/pypower8 — package design (draft 2)

Status: draft, 2026-11-30 (first port: power flow and OPF core); speed changes of issue #7 revised 2026-12-04; DC line extension (issue #9) added 2026-12-04

## Purpose

`pypower8` ports the MATPOWER 8.1 legacy core to Python with the API of
PYPOWER 5.1.16, so it can replace the PYPOWER copy vendored in `arras`
(`arras._pypower`) without code changes. The goals are speed and
robustness: return the MATPOWER 8.1 results, solve faster than PYPOWER, and
not fail on cases PYPOWER fails on.

In scope: AC power flow (Newton variants, fast-decoupled, Gauss-Seidel,
implicit Z-bus Gauss), DC power flow, Q limit enforcement, ZIP loads, AC and
DC OPF with MIPS, user costs and constraints, userfcn callbacks and the DC
line extension (`toggle_dcline`), case I/O, printing.

Excluded for now: continuation power flow, `uopf`, the MP-Core framework
(MATPOWER `run_pf`/`run_opf` and its classes), MOST, SDP_PF, and new
interfaces to external solvers.

## Decisions settled

| # | Decision |
|---|---|
| 1 | The public API is that of PYPOWER 5.1.16 as vendored in `arras`: same module names, function names, parameter names and order, case format, `ppoption` keys, and result dict keys. New parameters are added only at the end with defaults. |
| 2 | Port the MATPOWER 8.1 **legacy core** (`runpf.m`, `opf.m`, `mips.m`, ...), not MP-Core. It maps one-to-one onto the PYPOWER modules. |
| 3 | Where MATPOWER 8.1 changed results from MATPOWER 5 (Q limits keep gens in service, DC OPF sets Vm = 1, OPF start point, ZIP loads), follow MATPOWER 8.1 and list the change in the package docstring. |
| 4 | Fix PYPOWER bugs that change results (integer array truncation, dropped `fparm`, unapplied sparse `A`/`N` reordering, crash when no branch has a flow limit) rather than reproduce them. |
| 5 | Speed comes from building sparse structures once and filling values by gather or `bincount` (power flow Jacobian on the Ybus pattern, OPF Jacobian and Hessian templates), closed-form branch derivatives, and SuperLU with minimum degree ordering on A'+A for the power flow. No compiled extensions; numpy and scipy only. The MIPS KKT matrix is filled on a pattern computed at the first iteration, and MIPS keeps `spsolve` (COLAMD) as its linear solver (issue #7, 2026-12-04). |
| 6 | MATPOWER 8.1 option names are added to `ppoption` in PYPOWER style (`PF_CURRENT_BALANCE`, `PF_V_CARTESIAN`, `PF_NR_LIN_SOLVER`, `PF_MAX_IT_ZG`, `OPF_USE_VG`, `MIPS_STEP_CONTROL`, `MIPS_LINSOLVER`, `EXP_SYS_WIDE_ZIP_LOADS_PW/QW`); `PF_ALG` accepts MATPOWER names (`'NR-IC'`, `'FDXB'`, ...). `OPF_FLOW_LIM` accepts MATPOWER's `opf.flow_lim` letters; `1`/`'P'` is MATPOWER 8.1's signed, unsquared real power limit and `3`/`'2'` its squared one (PYPOWER's `1`). |
| 7 | `loadcase` reads MATPOWER `.m` case files (and `.m.gz`) directly with a safe parser, so MATPOWER's test cases are used without conversion. The parser also applies the post-matrix statements MATPOWER data files use (idx names, scalar variables, `mpc.F(rows, cols) = expr`, `if` blocks) and raises on any other statement that changes the case data, so no file is read with its unit conversions skipped. |
| 8 | Validation compares with MATPOWER 8.1 results computed by Octave (`_validate/make_reference.m`); the benchmark compares with PYPOWER 5.1 on identical case data. Both are run by hand, not in CI. |
| 9 | Solver functions are not re-exported from `pypower8/__init__.py`; doing so would replace the module attribute and break `import pypower8.runpf as m`. |
| 10 | The MATPOWER 8.1 tests (`t_pf_ac`, `t_pf_dc`, parts of `t_opf_mips`, `t_opf_dc_mips`) are ported with their reference `.mat` files and tolerances. |
| 11 | DC lines use the MATPOWER 8.1 `toggle_dcline` extension (two linked dummy generators per in-service line, added by userfcn callbacks), with the PYPOWER 5.1.16 module names and callback signatures (no `mpopt` argument). `idx_dcline` provides the constants both as module attributes and as PYPOWER's dict `c`. `add_userfcn` raises on an unknown stage or a duplicate callback, as MATPOWER 8.1 does. Tested by a port of `t_dcline.m` (issue #9, 2026-12-04). |

## Conventions inherited

- Eudoxys package layout, CI, docs, and manifest rules (`eudoxys-package`
  skill).
- MATPOWER case format and units (MW, MVAr, p.u., degrees, $/MWh).

## Module layout

```
pypower8/
  # entry points (PYPOWER API)
  runpf.py rundcpf.py      power flow: runpf(casedata, ppopt, fname, solvedcase)
  runopf.py rundcopf.py    OPF: runopf(casedata, ppopt, fname, solvedcase)
  opf.py                   opf(casedata, A, l, u, ppopt, N, fparm, H, Cw, ...)
  ppoption.py              options dict
  loadcase.py savecase.py  case I/O (.py, .mat, .m, .m.gz)
  printpf.py               MATPOWER text report
  # power flow
  newtonpf.py              polar power balance Newton (fast path)
  newtonpf_[SI]_*.py       other Newton formulations (via _newton.py)
  fdpf.py gausspf.py zgausspf.py dcpf.py
  makeYbus.py makeSbus.py makeSdzip.py makeB.py makeBdc.py bustypes.py pfsoln.py
  dSbus_dV.py dImis_dV.py d*br*_dV*.py   derivatives (PYPOWER API)
  # OPF
  opf_setup.py opf_model.py opf_execute.py opf_args.py
  pipsopf_solver.py        AC OPF with MIPS (uses _acopf.ACOPF)
  dcopf_solver.py qps_pips.py pips.py pipsver.py
  opf_costfcn.py opf_consfcn.py opf_hessfcn.py   PYPOWER API (not used by the solver)
  # extensions
  add_userfcn.py remove_userfcn.py run_userfcn.py   userfcn callbacks
  toggle_dcline.py         DC lines: toggle_dcline(ppc, on_off)
  # data
  case*.py idx_*.py caseformat.py
  # private
  _acopf.py _jacobian.py _newton.py _common.py _mcase.py
  # planned
  runcpf.py                continuation power flow
```

## Contracts

- `runpf(casedata, ppopt=None, fname='', solvedcase='')` returns
  `(results, success)`; `results` has the PYPOWER keys plus `iterations`.
- `runopf(...)`, `rundcopf(...)`, `opf(...)` return the PYPOWER results
  dict (`f`, `x`, `mu`, `var`, `lin`, `nln`, `raw`, `om`, `success`, `et`).
- Case arrays are float `numpy` arrays with the `idx_*` column layout.

## Method

1. Load and copy the case once (`loadcase`), convert to internal indexing
   (`ext2int`).
2. Power flow: build Ybus, Sbus (with ZIP loads), solve with the selected
   algorithm, repeat for Q limits, compute flows (`pfsoln`).
3. OPF: build the OPF model (`opf_setup`), solve with MIPS (`pips`) using
   `_acopf.ACOPF` for constraints, gradients, and Hessian.
4. Convert back (`int2ext`), print, save.

Differences from MATPOWER 8.1 are reported in `_validate/README.md`, not
forced to match.

## Dependencies and gaps in sibling packages

| need | status |
|---|---|
| none | numpy, scipy only |

## Known issues to handle

- PYPOWER code is still used in `ext2int`, `int2ext`, `opf_model`,
  `opf_setup`, and `dcopf_solver`. Issue #7 (2026-12-04) replaced their
  dense linear constraint matrix and deep copies; the DC OPF is 1.4 to 2.6
  times faster than before that change.
- MATPOWER 8.1 defaults to MP-Core, whose results differ slightly from the
  legacy core (DC `Qg = 0`, OPF iteration counts). The reference data were
  generated with the default (MP-Core); the comparison skips `Qg` in DC runs.

## Open questions

1. Should arras switch its imports to `pypower8` directly, or keep a thin
   `arras._pypower` shim that re-exports `pypower8` modules?
2. Which of the excluded features (continuation power flow, `uopf`) does
   arras or its users need next?
