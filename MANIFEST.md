# MANIFEST

Map of the `eudoxys/pypower8` repository. Every tracked file is covered by
one row or glob below; check with `python .github/check_manifest.py`.
Update this file in the same PR that adds, moves, or deletes a file.

## Start here

1. `CLAUDE.md` — conventions and working rules
2. `DESIGN.md` — agreed design, decisions, planned modules
3. `pypower8/__init__.py` — package docs (algorithms, changes from PYPOWER)
4. `pypower8/runpf.py`, `pypower8/pipsopf_solver.py` — power flow and AC OPF drivers

## Task index

- Change a power flow algorithm: `pypower8/newtonpf.py` (polar NR), `pypower8/_newton.py` (other NR formulations), `fdpf.py`, `gausspf.py`, `zgausspf.py`; test in `_test/test_pf_matpower.py`; re-run `_validate/validate_reference.py`
- Change the AC OPF: `pypower8/_acopf.py` (constraints, derivatives, Hessian), `pipsopf_solver.py` (start point, results), `pips.py` (MIPS); test in `_test/test_opf_matpower.py`
- Add a `ppoption` key: `pypower8/ppoption.py` (append; never rename keys)
- Check PYPOWER API compatibility: `_test/test_compat.py` against `_test/data/pypower516_*.json`
- Change the DC line model: `pypower8/toggle_dcline.py`; test in `_test/test_dcline.py`
- Add a CLI option: `pypower8/cli.py`, `pypower8/__init__.py` Syntax section, `_test/test_cli.py`
- Regenerate MATPOWER reference data: `pypower8/_validate/make_reference.m` (Octave + MATPOWER 8.1), then gzip the CSVs
- Re-run validation or benchmark: `python -m pypower8._validate.validate_reference`, `python -m pypower8._validate.benchmark`; update `_validate/README.md`
- Find a public test case: `examples/README.md` (Public Models)
- Release: `pyproject.toml` version; see the eudoxys-package skill checklist

## Package

| Path | Purpose | Notes |
|---|---|---|
| `pypower8/__init__.py` | package docs | pdoc landing page; no solver re-exports (DESIGN #9) |
| `pypower8/cli.py` | CLI `main()` | entry point `pypower8`; `_test/test_cli.py` |
| `pypower8/runpf.py` | AC/DC power flow driver | MATPOWER 8.1 legacy `runpf`; `_test/test_pf_matpower.py` |
| `pypower8/rundcpf.py` | DC power flow wrapper | `_test/test_pf_matpower.py` |
| `pypower8/runopf.py` | OPF driver | `_test/test_opf_matpower.py` |
| `pypower8/rundcopf.py` | DC OPF wrapper | not in arras._pypower; `_test/test_opf_matpower.py` |
| `pypower8/opf.py` | OPF entry with user constraints/costs | PYPOWER 5.1 |
| `pypower8/ppoption.py` | options | MATPOWER 8.1 keys added |
| `pypower8/ppver.py` | version info | |
| `pypower8/loadcase.py` | case loading (.py, .mat, .m, .m.gz) | casts arrays to float |
| `pypower8/savecase.py` | case saving | PYPOWER 5.1 |
| `pypower8/printpf.py` | text report | PYPOWER 5.1 |
| `pypower8/newtonpf.py` | Newton power flow, polar power balance | fast path (`_jacobian.py`) |
| `pypower8/newtonpf_*.py` | other Newton formulations | thin wrappers of `_newton.py` |
| `pypower8/fdpf.py` | fast-decoupled power flow | |
| `pypower8/gausspf.py` | Gauss-Seidel power flow | |
| `pypower8/zgausspf.py` | implicit Z-bus Gauss power flow | new in pypower8 |
| `pypower8/dcpf.py` | DC power flow | |
| `pypower8/pfsoln.py` | power flow solution update | MATPOWER 8.1 |
| `pypower8/bustypes.py` | ref/pv/pq bus indexes | |
| `pypower8/make*.py` | Ybus, Sbus, ZIP loads, B matrices, OPF constraint matrices | `makeSdzip.py` new |
| `pypower8/d*_dV*.py` | power flow and branch flow derivatives | PYPOWER API |
| `pypower8/opf_setup.py` | builds the OPF model | PYPOWER 5.1 + `OPF_USE_VG` |
| `pypower8/opf_model.py` | OPF model class | PYPOWER 5.1, user cost fix, COO linear constraints; `_test/test_speed_guards.py` |
| `pypower8/opf_execute.py` | runs the OPF solver | PYPOWER 5.1 |
| `pypower8/opf_args.py` | OPF argument parsing | PYPOWER 5.1 |
| `pypower8/opf_costfcn.py` | OPF cost (PYPOWER API) | not used by the MIPS solver |
| `pypower8/opf_consfcn.py` | OPF constraints (PYPOWER API) | not used by the MIPS solver |
| `pypower8/opf_hessfcn.py` | OPF Hessian (PYPOWER API) | not used by the MIPS solver |
| `pypower8/pipsopf_solver.py` | AC OPF with MIPS | MATPOWER 8.1 start point |
| `pypower8/dcopf_solver.py` | DC OPF | sets Vm = 1 (MATPOWER 8.1) |
| `pypower8/pips.py` | MIPS 1.5 interior point solver | KKT matrix on a fixed pattern (`_KKTPattern`); `_test/test_speed_guards.py` |
| `pypower8/pipsver.py` | MIPS version | |
| `pypower8/qps_*.py` | QP solver interfaces | PYPOWER 5.1; only `qps_pips` tested |
| `pypower8/ipoptopf_solver.py` | IPOPT AC OPF | PYPOWER 5.1, untested |
| `pypower8/*_options.py` | external solver options | PYPOWER 5.1, untested |
| `pypower8/ext2int.py` | external to internal indexing | PYPOWER 5.1 |
| `pypower8/int2ext.py` | internal to external indexing | PYPOWER 5.1 |
| `pypower8/e2i_*.py` | data reordering to internal | sparse reorder fix |
| `pypower8/i2e_*.py` | data reordering to external | |
| `pypower8/get_reorder.py` | reordering helper | |
| `pypower8/set_reorder.py` | reordering helper | |
| `pypower8/idx_*.py` | column index constants | unchanged from PYPOWER; `idx_dcline` also has module constants |
| `pypower8/case*.py` | PYPOWER 5.1 case files | unchanged data; `caseformat.py` is docs |
| `pypower8/hasPQcap.py` | gen PQ capability test | |
| `pypower8/isload.py` | dispatchable load test | |
| `pypower8/polycost.py` | polynomial cost evaluation | |
| `pypower8/pqcost.py` | P/Q cost split | |
| `pypower8/totcost.py` | total generator cost | |
| `pypower8/update_mupq.py` | PQ capability multipliers | |
| `pypower8/run_userfcn.py` | user callbacks | |
| `pypower8/add_userfcn.py` | register a user callback | MATPOWER 8.1 errors; `_test/test_dcline.py` |
| `pypower8/remove_userfcn.py` | unregister a user callback | `_test/test_dcline.py` |
| `pypower8/toggle_dcline.py` | DC line extension (userfcn callbacks) | MATPOWER 8.1; `_test/test_dcline.py` |
| `pypower8/util.py` | helpers | PYPOWER 5.1 |
| `pypower8/_acopf.py` | AC OPF constraints, derivatives, Hessian | fast path; `_test/test_opf_matpower.py` |
| `pypower8/_jacobian.py` | power flow derivatives on the Ybus pattern | fast path |
| `pypower8/_newton.py` | Newton formulations (S/I, polar/cartesian/hybrid) | |
| `pypower8/_common.py` | linear solver, Sbus helpers, algorithm names | |
| `pypower8/_mcase.py` | MATPOWER `.m` case reader | safe parser, no code execution |
| `pypower8/_compat.py` | Python 2 compatibility flag | kept for API compatibility |
| `pypower8/LICENSE_*` | MATPOWER and PYPOWER BSD licenses | |

## Tests and validation

| Path | Purpose | Notes |
|---|---|---|
| `pypower8/_test/README.md` | how to run tests | |
| `pypower8/_test/conftest.py` | test setup | |
| `pypower8/_test/test_cli.py` | CLI | |
| `pypower8/_test/test_pf_matpower.py` | MATPOWER `t_pf_ac`, `t_pf_dc` port | all 11 algorithms |
| `pypower8/_test/test_opf_matpower.py` | MATPOWER `t_opf_mips`, `t_opf_dc_mips` port (subset) | |
| `pypower8/_test/test_compat.py` | PYPOWER 5.1.16 API compatibility | |
| `pypower8/_test/test_mcase.py` | `.m` reader post-matrix statements (unit conversions) | |
| `pypower8/_test/test_flow_lim.py` | `OPF_FLOW_LIM` types; `_acopf` vs `opf_consfcn`/`opf_hessfcn` vs finite differences | |
| `pypower8/_test/test_dcline.py` | MATPOWER `t_dcline` port; userfcn registration, PYPOWER signatures, DC line report and save | issue #9 |
| `pypower8/_test/test_speed_guards.py` | KKT pattern vs sparse products, MIPS default linear solver, COO linear constraints, `makeB` vs `makeYbus` | issue #7 |
| `pypower8/_test/data/README.md` | test data provenance | |
| `pypower8/_test/data/*.m` | MATPOWER test cases | curated, from MATPOWER 8.1 `lib/t` (and `case9.m` from `data`) |
| `pypower8/_test/data/*.mat` | MATPOWER reference solutions | curated, from MATPOWER 8.1 `lib/t` |
| `pypower8/_test/data/*.json` | arras._pypower API snapshot | generated from arras |
| `pypower8/_validate/README.md` | validation and benchmark report | |
| `pypower8/_validate/make_reference.m` | writes MATPOWER 8.1 reference results | Octave |
| `pypower8/_validate/validate_reference.py` | compares with MATPOWER 8.1 | ~10 s |
| `pypower8/_validate/benchmark.py` | speed comparison with PYPOWER 5.1 | ~6 min; needs arras or PYPOWER |
| `pypower8/_validate/data/README.md` | validation data provenance | |
| `pypower8/_validate/data/cases/*.m.gz` | MATPOWER 8.1 case files | curated, 200 KB total |
| `pypower8/_validate/data/matpower81_*.csv.gz` | MATPOWER 8.1 results | generated by `make_reference.m`; 2.3 MB total, don't read |
| `pypower8/_validate/data/matpower81_summary.csv` | MATPOWER 8.1 run summary | generated by `make_reference.m` |
| `pypower8/_validate/data/validation_results.csv` | comparison results | generated by `validate_reference.py` |
| `pypower8/_validate/data/benchmark_results*.csv` | benchmark results | generated by `benchmark.py` |

## Examples

| Path | Purpose | Notes |
|---|---|---|
| `examples/README.md` | public MATPOWER/PYPOWER case catalog with URLs and pypower8 test results | tested 2026-12-04 |

## Repository

| Path | Purpose | Notes |
|---|---|---|
| `README.md` | user overview | |
| `CLAUDE.md` | assistant guidance | |
| `DESIGN.md` | package design | |
| `MANIFEST.md` | this file | |
| `CONTRIBUTING.md` | contributor guide | approved-issue rule |
| `RELEASE.md` | release checklist | |
| `TODO.md` | roadmap | |
| `pyproject.toml` | packaging | version here |
| `requirements.txt` | dependencies | numpy, scipy |
| `Makefile` | `make docs`, `make test` | |
| `LICENSE` | MIT | |
| `COPYRIGHT.md` | copyright notice | MATPOWER/PYPOWER attribution |
| `.gitignore` | | |
| `.gitattributes` | | |
| `pypower8/.gitignore` | generated-output ignores | |
| `.github/workflows/*.yaml` | CI: tests, docs, approved-issue check, issue assignment | |
| `.github/check_manifest.py` | checks this file | |

## Don't read

`docs/` (generated), `.venv/`, caches, `pypower8/_validate/data/*.csv.gz`
(use `zcat ... | head`), `pypower8/case300.py` and other large case files
unless needed.
