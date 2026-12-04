Test data
---------

Files copied unchanged from MATPOWER 8.1 (`lib/t/`, and `data/` for
`case9.m`), retrieved 2026-11-30 (`t_case9_dcline.m` and `case9.m`
2026-12-04)
from https://matpower.org (MATPOWER 8.1, released 12-Jul-2025). The
reference solutions were computed by MATPOWER and are used by its own test
suite.

| File | Content | Used by |
|---|---|---|
| `t_case9_pf.m` | 9-bus power flow case (version 1 format, bus 3 numbered 30) | `test_pf_matpower.py` |
| `t_case9_opf.m` | 9-bus OPF case (bus 3 numbered 30, PWL cost on gen 2) | `test_opf_matpower.py` |
| `t_case9_opfv2.m` | 9-bus OPF case with angle limits and capability curves | `test_opf_matpower.py` |
| `t_case9_dcline.m` | `t_case9_opfv2` with four DC lines and DC line costs | `test_dcline.py` |
| `case9.m` | MATPOWER 8.1 `data/case9.m` (generator voltage setpoints differ from `pypower8.case9`, which is PYPOWER's) | `test_dcline.py` |
| `soln9_pf.mat`, `soln9_pf_vg.mat` | AC power flow solutions (`bus_soln`, `gen_soln`, `branch_soln`) | `test_pf_matpower.py` |
| `soln9_dcpf.mat` | DC power flow solution | `test_pf_matpower.py` |
| `soln9_opf.mat`, `soln9_opf_Plim.mat`, `soln9_opf_ang.mat`, `soln9_opf_vg.mat` | AC OPF solutions (`f_soln` and the above) | `test_opf_matpower.py` |
| `soln9_dcopf.mat` | DC OPF solution | `test_opf_matpower.py` |

Generated in this repository:

| File | Content | How |
|---|---|---|
| `pypower516_api.json` | module, function signature, class, and `idx_*` constant listing of `arras._pypower` (PYPOWER 5.1.16) | `inspect` over every `arras._pypower` module (arras main, 2026-11-30) |
| `pypower516_results.json` | result dict keys and value types of `runpf` (case9), `runopf` (case30), and DC `runopf`, and the `ppoption` keys | run with `arras._pypower` |

The MATPOWER files are distributed under MATPOWER's terms (see
`../../LICENSE_MATPOWER`).
