Validation data
---------------

## `cases/*.m.gz`

MATPOWER 8.1 case files (`data/*.m` in the MATPOWER 8.1 distribution,
https://matpower.org, retrieved 2026-11-30), gzipped, otherwise unchanged:
`case4gs`, `case6ww`, `case9`, `case14`, `case24_ieee_rts`, `case30`,
`case_ieee30`, `case39`, `case57`, `case89pegase`, `case118`, `case300`,
`case1354pegase`, `case2383wp`. Each file's header names its source and
citation; the PEGASE and Polish (`case2383wp`) cases ask to be cited when
used. These files are not covered by MATPOWER's BSD license.

Several differ from the PYPOWER 5.1 copies of the same names (for example
the MATPOWER 8.1 `case14`, `case57`, `case118`, and `case300` have no branch
flow limits).

## `matpower81_<case>_<run>.csv.gz`, `matpower81_summary.csv`

Results of MATPOWER 8.1 with GNU Octave 8, written by
`../make_reference.m` with MATPOWER's default options (MATPOWER 8.1 runs
its MP-Core framework by default) and:

| run | MATPOWER options |
|---|---|
| `pf_nr` | `pf.alg = 'NR'` |
| `pf_fdxb` | `pf.alg = 'FDXB'` |
| `pf_fdbx` | `pf.alg = 'FDBX'` |
| `pf_gs` | `pf.alg = 'GS'` (cases up to 300 buses) |
| `pf_dc` | `model = 'DC'` |
| `pf_nr_qlim` | `pf.alg = 'NR'`, `pf.enforce_q_lims = 1` |
| `opf_ac` | `opf.ac.solver = 'MIPS'` |
| `opf_dc` | `model = 'DC'`, `opf.dc.solver = 'MIPS'` |

Each result file has columns `table,row,column,value`: `bus` rows give
`VM` (p.u.), `VA` (degrees), and for OPF runs `LAM_P` ($/MWh); `gen` rows
give `PG`, `QG` (MW, MVAr); `branch` rows give `PF`, `QF`, `PT`, `QT`
(MW, MVAr). Rows are 1-based in case order. 108 runs; 2.3 MB compressed.

The summary has one row per run: `case,run,success,iterations,f,et_s`
(`f` is the OPF objective in $/h, `NaN` for power flow; `et_s` is the
Octave solve time in seconds, including MATPOWER's setup).

## `validation_results.csv`

Written by `../validate_reference.py`: for each run, success and iteration
counts of MATPOWER and pypower8, the largest absolute differences in `VM`,
`VA`, power (`PG`, `QG`, `PF`, `QF`, `PT`, `QT`), and `LAM_P`, the relative
objective difference, and the status.

## `benchmark_results.csv`, `benchmark_results_pypower.csv`

Written by `../benchmark.py`: for each case and run, solve times (ms, median
of warm runs), number of timed runs, iterations, success flags, and largest
`VM`/`VA` differences for pypower8 and PYPOWER 5.1 (`arras._pypower`), on
the MATPOWER 8.1 case files and on the PYPOWER 5.1 case files respectively.
