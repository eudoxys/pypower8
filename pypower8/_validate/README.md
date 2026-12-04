Validation
----------

This folder answers two questions about pypower8:

1. Does it return the MATPOWER 8.1 results on the MATPOWER test cases?
2. How much faster is it than PYPOWER 5.1 (the MATPOWER 5 port vendored in
   `arras` as `arras._pypower`) on the same cases, and does it solve the
   cases PYPOWER solves?

Validation run date 2026-12-04, after the speed changes of issue #7
(branch `speedup-pf-opf`): Python 3.12.13, numpy 2.5.3, scipy 1.18.1.
PYPOWER comparison run date 2026-11-30, pypower8 at the first port (branch
`port-matpower-8.1`). Benchmark machine: Python 3.12.3, numpy 2.5.5, scipy 1.18.1, x86_64 Linux, 4 CPUs; pypower8 dev, reference `arras._pypower`.
The speed changes of issue #7 are measured separately (see
[Speed changes of issue #7](#speed-changes-of-issue-7)).

## Summary

- **Validation.** 108 of 108 runs on 14 MATPOWER 8.1 cases (4 to 2383
  buses; Newton, fast-decoupled XB and BX, Gauss-Seidel, DC power flow,
  Newton with Q limits, AC OPF, DC OPF) give the same success flag as
  MATPOWER 8.1, and all but one give the same iteration count. In the 101
  runs that converge and have a unique solution, the largest differences
  are 1.5e-9 p.u. in voltage magnitude, 5.4e-7 degrees in angle, 1.6e-4
  MW/MVAr in power, and 5.3e-8 $/MWh in price, and the OPF objectives agree
  to 1e-11 (relative). 5 runs fail in both MATPOWER and pypower8; one of
  them, the DC OPF on `case2383wp`, stops at iteration 98 in pypower8 (step
  size below `MIPS_ALPHA_MIN`) instead of at the 150-iteration limit (see
  below). In the other 2 runs (DC OPF on `case89pegase` and
  `case1354pegase`) the objective and prices agree to 1e-14 and 5e-12, and
  the dispatch differs by up to 3.3 MW: these DC OPF problems have more
  than one optimal dispatch.
- **Speed.** On the same case data (both tables below), pypower8 is
  faster than PYPOWER 5.1 by a factor of 1.9 to 4.6 for Newton power flow,
  1.2 to 2.4 for fast-decoupled, 10 to 20 for Gauss-Seidel, 6.7 to 30 for
  the AC OPF (the factor grows with case size), and 1.1 to 1.5 for the DC
  OPF. The DC power flow takes about the same time in both (2 to 8 ms;
  ratios 0.8 to 1.6 are within the timing noise).
  Where both solve, they take the same number of iterations and agree to
  2.2e-9 p.u. in voltage magnitude.
- **Robustness.** PYPOWER 5.1 stops with an error on the AC OPF of 5 of the
  12 MATPOWER 8.1 cases (`case14`, `case_ieee30`, `case57`, `case118`,
  `case300`); pypower8 solves all 12.

## Validation against MATPOWER 8.1

    python -m pypower8._validate.validate_reference

### Inputs

| Input | File | Basis |
| ----- | ---- | ----- |
| MATPOWER 8.1 cases | `data/cases/*.m.gz` | MATPOWER 8.1 `data/` folder, unchanged |
| MATPOWER 8.1 results | `data/matpower81_<case>_<run>.csv.gz` | `make_reference.m` with GNU Octave 8.4 and MATPOWER 8.1 defaults |
| MATPOWER 8.1 run summary | `data/matpower81_summary.csv` | success flag, iterations, objective, solve time |

### Procedure

1. `make_reference.m` runs each case with MATPOWER 8.1 (`runpf`,
   `runopf`) for each run type and writes bus `VM`, `VA` (and `LAM_P` for
   OPF), gen `PG`, `QG`, and branch `PF`, `QF`, `PT`, `QT`. Gauss-Seidel is
   run on cases up to 300 buses.
2. `validate_reference.py` loads each case file with `pypower8.loadcase`,
   solves it with `runpf`, `runopf`, or `rundcopf` using the same options,
   and takes the largest absolute difference of each quantity.
3. A run passes if the success flags agree and, when MATPOWER succeeded,
   the differences are within these tolerances (chosen before the results
   were reviewed, from MATPOWER's own test tolerances):

   | quantity | power flow | OPF |
   |---|---|---|
   | `VM` (p.u.) | 1e-6 | 1e-4 |
   | `VA` (degrees) | 1e-4 | 1e-2 |
   | powers (MW, MVAr) | 1e-4 | 1e-2 |
   | `LAM_P` ($/MWh) | | 1e-3 |
   | objective (relative) | | 1e-6 |

   A DC or AC OPF whose objective agrees to 1e-9 and prices to 1e-3 but
   whose dispatch is outside the tolerance is reported as "same f, other
   optimum".

### Results

| case | run | success (MATPOWER / pypower8) | iterations (MATPOWER / pypower8) | max dVm (p.u.) | max dVa (deg) | max dS (MW, MVAr) | max dλP ($/MWh) | rel. df | status |
|---|---|---|---|---|---|---|---|---|---|
| case4gs | pf_nr | 1 / 1 | 3 / 3 | 2.6e-13 | 1.3e-12 | 4.8e-10 |  |  | pass |
| case4gs | pf_fdxb | 1 / 1 | 6 / 6 | 4.3e-13 | 4.2e-12 | 4.7e-10 |  |  | pass |
| case4gs | pf_fdbx | 1 / 1 | 6 / 6 | 4.7e-13 | 4.7e-12 | 3.8e-10 |  |  | pass |
| case4gs | pf_gs | 1 / 1 | 28 / 28 | 3.0e-13 | 2.6e-12 | 4.5e-10 |  |  | pass |
| case4gs | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 4.3e-12 | 3.3e-10 |  |  | pass |
| case4gs | pf_nr_qlim | 0 / 0 | 3 / 3 | 2.6e-13 | 1.3e-12 | 4.8e-10 |  |  | pass |
| case6ww | pf_nr | 1 / 1 | 3 / 3 | 2.0e-12 | 4.6e-12 | 4.1e-10 |  |  | pass |
| case6ww | pf_fdxb | 1 / 1 | 9 / 9 | 4.4e-12 | 4.6e-12 | 1.3e-10 |  |  | pass |
| case6ww | pf_fdbx | 1 / 1 | 8 / 8 | 3.8e-12 | 3.9e-12 | 5.2e-11 |  |  | pass |
| case6ww | pf_gs | 1 / 1 | 81 / 81 | 4.0e-12 | 3.3e-12 | 4.2e-10 |  |  | pass |
| case6ww | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 3.6e-12 | 4.9e-11 |  |  | pass |
| case6ww | pf_nr_qlim | 1 / 1 | 3 / 3 | 2.0e-12 | 4.6e-12 | 4.1e-10 |  |  | pass |
| case6ww | opf_ac | 1 / 1 | 9 / 9 | 1.7e-12 | 2.9e-12 | 5.0e-11 | 4.2e-11 | 1.1e-12 | pass |
| case6ww | opf_dc | 1 / 1 | 9 / 9 | 0.0e+00 | 4.7e-12 | 4.8e-11 | 4.7e-11 | 4.3e-13 | pass |
| case9 | pf_nr | 1 / 1 | 4 / 4 | 4.0e-12 | 3.2e-12 | 5.0e-11 |  |  | pass |
| case9 | pf_fdxb | 1 / 1 | 6 / 6 | 4.2e-12 | 4.4e-12 | 1.5e-10 |  |  | pass |
| case9 | pf_fdbx | 1 / 1 | 6 / 6 | 4.2e-12 | 4.3e-12 | 2.7e-10 |  |  | pass |
| case9 | pf_gs | 1 / 1 | 210 / 210 | 5.0e-12 | 3.6e-12 | 2.0e-10 |  |  | pass |
| case9 | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 4.2e-12 | 4.8e-11 |  |  | pass |
| case9 | pf_nr_qlim | 1 / 1 | 4 / 4 | 4.0e-12 | 3.2e-12 | 5.0e-11 |  |  | pass |
| case9 | opf_ac | 1 / 1 | 11 / 11 | 4.6e-12 | 2.8e-12 | 4.5e-10 | 4.2e-11 | 3.6e-14 | pass |
| case9 | opf_dc | 1 / 1 | 8 / 8 | 0.0e+00 | 4.0e-12 | 9.4e-11 | 4.6e-11 | 5.2e-13 | pass |
| case14 | pf_nr | 1 / 1 | 2 / 2 | 4.3e-12 | 4.9e-11 | 2.6e-10 |  |  | pass |
| case14 | pf_fdxb | 1 / 1 | 6 / 6 | 5.1e-10 | 2.4e-09 | 2.3e-07 |  |  | pass |
| case14 | pf_fdbx | 1 / 1 | 8 / 8 | 6.7e-12 | 4.3e-11 | 1.1e-09 |  |  | pass |
| case14 | pf_gs | 1 / 1 | 103 / 103 | 4.8e-12 | 4.9e-11 | 4.8e-10 |  |  | pass |
| case14 | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 4.0e-11 | 9.1e-11 |  |  | pass |
| case14 | pf_nr_qlim | 1 / 1 | 5 / 5 | 4.7e-12 | 4.7e-11 | 2.9e-10 |  |  | pass |
| case14 | opf_ac | 1 / 1 | 11 / 11 | 4.5e-12 | 4.4e-11 | 4.5e-10 | 4.7e-11 | 2.9e-13 | pass |
| case14 | opf_dc | 1 / 1 | 10 / 10 | 0.0e+00 | 4.2e-11 | 3.4e-10 | 4.5e-11 | 4.7e-13 | pass |
| case24_ieee_rts | pf_nr | 1 / 1 | 4 / 4 | 2.4e-12 | 5.0e-11 | 4.6e-10 |  |  | pass |
| case24_ieee_rts | pf_fdxb | 1 / 1 | 8 / 8 | 3.1e-11 | 1.5e-09 | 3.9e-08 |  |  | pass |
| case24_ieee_rts | pf_fdbx | 1 / 1 | 9 / 9 | 5.3e-11 | 3.1e-10 | 5.9e-08 |  |  | pass |
| case24_ieee_rts | pf_gs | 1 / 1 | 535 / 535 | 5.0e-12 | 4.7e-11 | 4.9e-10 |  |  | pass |
| case24_ieee_rts | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 4.5e-11 | 4.8e-10 |  |  | pass |
| case24_ieee_rts | pf_nr_qlim | 1 / 1 | 4 / 4 | 2.4e-12 | 5.0e-11 | 4.6e-10 |  |  | pass |
| case24_ieee_rts | opf_ac | 1 / 1 | 13 / 13 | 4.8e-12 | 4.4e-11 | 5.0e-10 | 4.9e-11 | 6.2e-15 | pass |
| case24_ieee_rts | opf_dc | 1 / 1 | 25 / 25 | 0.0e+00 | 4.3e-11 | 4.9e-10 | 4.8e-11 | 9.7e-14 | pass |
| case30 | pf_nr | 1 / 1 | 3 / 3 | 5.0e-13 | 4.8e-12 | 4.9e-11 |  |  | pass |
| case30 | pf_fdxb | 1 / 1 | 11 / 11 | 4.7e-13 | 5.8e-12 | 5.2e-11 |  |  | pass |
| case30 | pf_fdbx | 1 / 1 | 8 / 8 | 4.6e-13 | 4.7e-12 | 5.2e-11 |  |  | pass |
| case30 | pf_gs | 1 / 1 | 670 / 670 | 4.9e-13 | 5.0e-12 | 4.9e-11 |  |  | pass |
| case30 | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 4.9e-12 | 4.3e-11 |  |  | pass |
| case30 | pf_nr_qlim | 1 / 1 | 3 / 3 | 5.0e-13 | 4.8e-12 | 4.9e-11 |  |  | pass |
| case30 | opf_ac | 1 / 1 | 15 / 15 | 1.1e-11 | 4.5e-10 | 2.9e-09 | 3.2e-10 | 4.7e-14 | pass |
| case30 | opf_dc | 1 / 1 | 9 / 9 | 0.0e+00 | 4.5e-12 | 4.8e-11 | 4.0e-12 | 1.4e-13 | pass |
| case_ieee30 | pf_nr | 1 / 1 | 2 / 2 | 4.8e-12 | 4.7e-11 | 3.3e-10 |  |  | pass |
| case_ieee30 | pf_fdxb | 1 / 1 | 7 / 7 | 4.4e-11 | 2.7e-10 | 1.1e-08 |  |  | pass |
| case_ieee30 | pf_fdbx | 1 / 1 | 8 / 8 | 1.6e-11 | 1.8e-10 | 5.4e-09 |  |  | pass |
| case_ieee30 | pf_gs | 1 / 1 | 492 / 492 | 4.8e-12 | 4.9e-11 | 4.8e-10 |  |  | pass |
| case_ieee30 | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 4.8e-11 | 2.7e-10 |  |  | pass |
| case_ieee30 | pf_nr_qlim | 1 / 1 | 5 / 5 | 4.8e-12 | 4.6e-11 | 3.8e-10 |  |  | pass |
| case_ieee30 | opf_ac | 1 / 1 | 11 / 11 | 4.6e-12 | 4.9e-11 | 4.6e-10 | 5.0e-11 | 2.7e-14 | pass |
| case_ieee30 | opf_dc | 1 / 1 | 10 / 10 | 0.0e+00 | 5.0e-11 | 1.3e-10 | 1.1e-11 | 3.1e-13 | pass |
| case39 | pf_nr | 1 / 1 | 1 / 1 | 4.9e-12 | 5.0e-11 | 4.9e-10 |  |  | pass |
| case39 | pf_fdxb | 1 / 1 | 4 / 4 | 4.6e-12 | 4.7e-11 | 4.9e-10 |  |  | pass |
| case39 | pf_fdbx | 1 / 1 | 4 / 4 | 4.9e-12 | 4.6e-11 | 4.9e-10 |  |  | pass |
| case39 | pf_gs | 1 / 1 | 66 / 66 | 4.9e-12 | 4.9e-11 | 4.9e-10 |  |  | pass |
| case39 | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 4.5e-11 | 4.9e-10 |  |  | pass |
| case39 | pf_nr_qlim | 1 / 1 | 3 / 3 | 4.5e-12 | 4.9e-11 | 5.0e-10 |  |  | pass |
| case39 | opf_ac | 1 / 1 | 16 / 16 | 4.8e-12 | 4.2e-11 | 4.9e-10 | 5.0e-11 | 3.1e-13 | pass |
| case39 | opf_dc | 1 / 1 | 11 / 11 | 0.0e+00 | 4.7e-11 | 4.9e-10 | 5.0e-11 | 6.6e-13 | pass |
| case57 | pf_nr | 1 / 1 | 3 / 3 | 4.5e-12 | 4.9e-11 | 5.0e-10 |  |  | pass |
| case57 | pf_fdxb | 1 / 1 | 7 / 7 | 1.1e-09 | 6.6e-08 | 3.3e-07 |  |  | pass |
| case57 | pf_fdbx | 1 / 1 | 9 / 9 | 4.5e-11 | 3.9e-10 | 5.0e-09 |  |  | pass |
| case57 | pf_gs | 1 / 1 | 518 / 518 | 4.7e-12 | 4.9e-11 | 4.7e-10 |  |  | pass |
| case57 | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 5.0e-11 | 4.4e-10 |  |  | pass |
| case57 | pf_nr_qlim | 1 / 1 | 3 / 3 | 4.5e-12 | 4.9e-11 | 5.0e-10 |  |  | pass |
| case57 | opf_ac | 1 / 1 | 10 / 10 | 5.0e-12 | 5.0e-11 | 3.9e-10 | 4.9e-11 | 2.6e-13 | pass |
| case57 | opf_dc | 1 / 1 | 8 / 8 | 0.0e+00 | 3.8e-11 | 4.6e-10 | 4.8e-11 | 1.1e-12 | pass |
| case89pegase | pf_nr | 1 / 1 | 5 / 5 | 5.0e-12 | 4.6e-11 | 3.2e-09 |  |  | pass |
| case89pegase | pf_fdxb | 1 / 1 | 8 / 8 | 1.3e-11 | 8.3e-11 | 6.5e-08 |  |  | pass |
| case89pegase | pf_fdbx | 1 / 1 | 8 / 8 | 2.2e-11 | 3.6e-10 | 1.3e-07 |  |  | pass |
| case89pegase | pf_gs | 0 / 0 | 1000 / 1000 | 5.0e-12 | 4.8e-11 | 3.7e-09 |  |  | pass |
| case89pegase | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 4.4e-11 | 2.9e-09 |  |  | pass |
| case89pegase | pf_nr_qlim | 1 / 1 | 5 / 5 | 5.0e-12 | 4.6e-11 | 3.2e-09 |  |  | pass |
| case89pegase | opf_ac | 1 / 1 | 25 / 25 | 8.4e-10 | 5.4e-07 | 1.6e-04 | 2.7e-08 | 9.7e-12 | pass |
| case89pegase | opf_dc | 1 / 1 | 10 / 10 | 0.0e+00 | 7.2e-05 | 1.3e-02 | 5.0e-12 | 7.0e-15 | same f, other optimum |
| case118 | pf_nr | 1 / 1 | 3 / 3 | 3.5e-12 | 5.0e-11 | 4.7e-10 |  |  | pass |
| case118 | pf_fdxb | 1 / 1 | 8 / 8 | 4.5e-12 | 7.7e-11 | 1.4e-09 |  |  | pass |
| case118 | pf_fdbx | 1 / 1 | 7 / 7 | 1.7e-11 | 2.7e-10 | 9.6e-09 |  |  | pass |
| case118 | pf_gs | 0 / 0 | 1000 / 1000 | 4.7e-12 | 5.0e-11 | 4.8e-10 |  |  | pass |
| case118 | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 5.0e-11 | 4.5e-10 |  |  | pass |
| case118 | pf_nr_qlim | 1 / 1 | 6 / 6 | 4.6e-12 | 5.0e-11 | 4.9e-10 |  |  | pass |
| case118 | opf_ac | 1 / 1 | 14 / 14 | 5.0e-12 | 5.0e-11 | 5.0e-10 | 4.9e-11 | 3.2e-12 | pass |
| case118 | opf_dc | 1 / 1 | 11 / 11 | 0.0e+00 | 4.9e-11 | 4.8e-10 | 5.0e-13 | 1.2e-12 | pass |
| case300 | pf_nr | 1 / 1 | 5 / 5 | 5.0e-12 | 5.2e-11 | 5.1e-10 |  |  | pass |
| case300 | pf_fdxb | 1 / 1 | 9 / 9 | 2.2e-10 | 1.3e-08 | 3.8e-07 |  |  | pass |
| case300 | pf_fdbx | 1 / 1 | 9 / 9 | 1.4e-09 | 1.3e-08 | 1.4e-06 |  |  | pass |
| case300 | pf_gs | 0 / 0 | 1000 / 1000 | 5.0e-12 | 5.0e-11 | 5.7e-10 |  |  | pass |
| case300 | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 5.0e-11 | 5.0e-10 |  |  | pass |
| case300 | pf_nr_qlim | 1 / 1 | 11 / 11 | 4.9e-12 | 5.1e-11 | 3.4e-09 |  |  | pass |
| case300 | opf_ac | 1 / 1 | 19 / 19 | 5.0e-12 | 5.6e-11 | 4.4e-09 | 5.0e-11 | 1.6e-13 | pass |
| case300 | opf_dc | 1 / 1 | 9 / 9 | 0.0e+00 | 5.4e-11 | 4.2e-09 | 4.4e-11 | 5.5e-13 | pass |
| case1354pegase | pf_nr | 1 / 1 | 4 / 4 | 5.0e-12 | 5.3e-11 | 5.0e-09 |  |  | pass |
| case1354pegase | pf_fdxb | 1 / 1 | 8 / 8 | 1.9e-10 | 4.3e-09 | 5.7e-07 |  |  | pass |
| case1354pegase | pf_fdbx | 1 / 1 | 9 / 9 | 4.1e-11 | 8.2e-10 | 1.2e-07 |  |  | pass |
| case1354pegase | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 5.1e-11 | 4.7e-09 |  |  | pass |
| case1354pegase | pf_nr_qlim | 1 / 1 | 9 / 9 | 5.0e-12 | 5.2e-11 | 4.8e-09 |  |  | pass |
| case1354pegase | opf_ac | 1 / 1 | 34 / 34 | 5.0e-12 | 9.0e-11 | 5.1e-09 | 5.0e-12 | 4.4e-13 | pass |
| case1354pegase | opf_dc | 1 / 1 | 11 / 11 | 0.0e+00 | 3.9e-02 | 3.3e+00 | 5.0e-12 | 1.0e-15 | same f, other optimum |
| case2383wp | pf_nr | 1 / 1 | 6 / 6 | 5.0e-12 | 6.5e-11 | 1.2e-09 |  |  | pass |
| case2383wp | pf_fdxb | 1 / 1 | 18 / 18 | 5.0e-12 | 6.1e-11 | 3.6e-09 |  |  | pass |
| case2383wp | pf_fdbx | 1 / 1 | 14 / 14 | 5.0e-12 | 9.2e-11 | 4.9e-09 |  |  | pass |
| case2383wp | pf_dc | 1 / 1 | 1 / 1 | 0.0e+00 | 7.7e-11 | 6.7e-10 |  |  | pass |
| case2383wp | pf_nr_qlim | 1 / 1 | 16 / 16 | 5.1e-12 | 9.5e-11 | 1.8e-09 |  |  | pass |
| case2383wp | opf_ac | 1 / 1 | 35 / 35 | 1.7e-10 | 2.4e-09 | 2.4e-07 | 5.3e-08 | 7.5e-13 | pass |
| case2383wp | opf_dc | 0 / 0 | 150 / 98 | 0.0e+00 | 2.6e+01 | 1.7e+03 | 1.9e+02 | 2.9e-01 | pass |

Runs with success 0 in both (`case4gs` with Q limits, Gauss-Seidel on
`case89pegase`, `case118`, `case300` within 1000 iterations, DC OPF on
`case2383wp` within 150 MIPS iterations) fail in MATPOWER 8.1 too; their
values are listed but not judged. The `case2383wp` DC OPF does not
converge: its convergence measures stall from about iteration 15. Before
issue #7, pypower8 reached the 150-iteration limit as MATPOWER does; with
the KKT matrix assembled on a fixed pattern (issue #7) rounding differs in
the last digits, the iterates drift apart from about iteration 15, and
MIPS stops at iteration 98 because the dual step size falls below
`MIPS_ALPHA_MIN`. Both outcomes are failures of the same stalled problem.

### Known gaps

- MATPOWER 8.1 runs its MP-Core framework by default, which is what
  `make_reference.m` used; pypower8 ports the legacy core. MP-Core sets
  `Qg` to 0 in DC models and the legacy core keeps the case values, so
  `QG` is not compared for DC runs. All other values and every iteration
  count agree, and spot checks with `exp.use_legacy_core = 1` (DC power
  flow and DC OPF on `case14`, `case89pegase`, `case1354pegase`; implicit
  Z-bus Gauss on `case9`, `case14`, `case118`) agree as well.
- Only the MIPS solvers are validated. The current balance and cartesian
  AC OPF formulations, continuation power flow, and external solvers are
  not ported or not validated.
- The MATPOWER test suite parts ported to `../_test` cover the remaining
  algorithms (Newton variants, implicit Z-bus Gauss) and OPF options.

## Speed comparison with PYPOWER 5.1

    python -m pypower8._validate.benchmark                    # MATPOWER 8.1 cases
    python -m pypower8._validate.benchmark --source pypower --run opf_ac --run opf_dc --run pf_nr

### Procedure

1. Load each case once with `pypower8.loadcase` (arrays as float) and give
   identical copies to `pypower8` and `arras._pypower`.
2. Turn off printing (`VERBOSE=0`, `OUT_ALL=0`); use the default options
   otherwise (`PF_ALG` 1, 2, 4; `PF_DC`; MIPS for the OPF).
3. Run each solver once to warm up, then time repeated runs (at least 3,
   and more until about 2 s have passed) and report the median.
4. Compare the solutions: largest differences in `VM` and `VA`.

The PYPOWER 5.1 case files differ from MATPOWER 8.1's for some cases (the
MATPOWER 8.1 `case14`, `case_ieee30`, `case57`, `case118`, and `case300`
have no branch flow limits). The second table uses the PYPOWER 5.1 case
files, which PYPOWER solves, so the AC OPF speed can be compared on every
IEEE case.

### Results: MATPOWER 8.1 case files

| case | buses | run | PYPOWER 5.1 (ms) | pypower8 (ms) | speedup | iterations (PYPOWER / pypower8) | success (PYPOWER / pypower8) | max dVm (p.u.) | max dVa (deg) |
|---|---:|---|---:|---:|---:|---|---|---:|---:|
| case9 | 9 | pf_nr | 8.79 | 2.43 | 3.6x | – / 4 | 1 / 1 | 4.4e-16 | 4.1e-14 |
| case9 | 9 | pf_fdxb | 4.42 | 2.62 | 1.7x | – / 6 | 1 / 1 | 0.0e+00 | 0.0e+00 |
| case9 | 9 | pf_gs | 122.32 | 11.93 | 10.3x | – / 210 | 1 / 1 | 1.1e-16 | 5.3e-15 |
| case9 | 9 | pf_dc | 1.58 | 1.33 | 1.2x | – / 1 | 1 / 1 | 0.0e+00 | 0.0e+00 |
| case9 | 9 | opf_ac | 251.85 | 27.87 | 9.0x | 11 / 11 | 1 / 1 | 4.4e-16 | 2.6e-14 |
| case9 | 9 | opf_dc | 14.19 | 12.04 | 1.2x | 8 / 8 | 1 / 1 | (2) | 8.0e-15 |
| case14 | 14 | pf_nr | 5.56 | 1.71 | 3.2x | – / 2 | 1 / 1 | 0.0e+00 | 0.0e+00 |
| case14 | 14 | pf_fdxb | 4.53 | 2.60 | 1.7x | – / 6 | 1 / 1 | 0.0e+00 | 0.0e+00 |
| case14 | 14 | pf_gs | 90.02 | 8.56 | 10.5x | – / 103 | 1 / 1 | 2.2e-16 | 8.9e-15 |
| case14 | 14 | pf_dc | 2.05 | 1.69 | 1.2x | – / 1 | 1 / 1 | 0.0e+00 | 0.0e+00 |
| case14 | 14 | opf_ac | error (1) | 22.41 | | – / 11 | – / 1 | | |
| case14 | 14 | opf_dc | 20.04 | 14.45 | 1.4x | 10 / 10 | 1 / 1 | (2) | 2.5e-14 |
| case24_ieee_rts | 24 | pf_nr | 8.90 | 2.67 | 3.3x | – / 4 | 1 / 1 | 4.4e-16 | 9.1e-14 |
| case24_ieee_rts | 24 | pf_fdxb | 4.65 | 2.81 | 1.7x | – / 8 | 1 / 1 | 4.4e-16 | 6.4e-14 |
| case24_ieee_rts | 24 | pf_gs | 924.89 | 82.63 | 11.2x | – / 535 | 1 / 1 | 2.2e-16 | 1.1e-14 |
| case24_ieee_rts | 24 | pf_dc | 1.91 | 1.58 | 1.2x | – / 1 | 1 / 1 | 0.0e+00 | 3.6e-15 |
| case24_ieee_rts | 24 | opf_ac | 357.76 | 43.20 | 8.3x | 13 / 13 | 1 / 1 | 2.0e-15 | 1.8e-13 |
| case24_ieee_rts | 24 | opf_dc | 42.00 | 35.90 | 1.2x | 25 / 25 | 1 / 1 | (2) | 7.5e-14 |
| case30 | 30 | pf_nr | 7.88 | 2.17 | 3.6x | – / 3 | 1 / 1 | 1.7e-15 | 1.5e-13 |
| case30 | 30 | pf_fdxb | 6.05 | 3.27 | 1.8x | – / 11 | 1 / 1 | 6.7e-16 | 9.3e-14 |
| case30 | 30 | pf_gs | 1134.52 | 79.70 | 14.2x | – / 670 | 1 / 1 | 4.4e-16 | 2.0e-14 |
| case30 | 30 | pf_dc | 1.52 | 1.96 | 0.8x | – / 1 | 1 / 1 | 0.0e+00 | 1.8e-15 |
| case30 | 30 | opf_ac | 359.95 | 44.19 | 8.1x | 15 / 15 | 1 / 1 | 4.0e-12 | 1.9e-10 |
| case30 | 30 | opf_dc | 17.10 | 14.12 | 1.2x | 9 / 9 | 1 / 1 | (2) | 1.1e-14 |
| case_ieee30 | 30 | pf_nr | 5.88 | 1.90 | 3.1x | – / 2 | 1 / 1 | 8.9e-16 | 1.4e-13 |
| case_ieee30 | 30 | pf_fdxb | 4.72 | 2.85 | 1.7x | – / 7 | 1 / 1 | 6.7e-16 | 9.9e-14 |
| case_ieee30 | 30 | pf_gs | 984.58 | 58.77 | 16.8x | – / 492 | 1 / 1 | 8.9e-16 | 6.0e-14 |
| case_ieee30 | 30 | pf_dc | 1.64 | 1.50 | 1.1x | – / 1 | 1 / 1 | 0.0e+00 | 0.0e+00 |
| case_ieee30 | 30 | opf_ac | error (1) | 25.25 | | – / 11 | – / 1 | | |
| case_ieee30 | 30 | opf_dc | 18.99 | 14.78 | 1.3x | 10 / 10 | 1 / 1 | (2) | 2.5e-14 |
| case39 | 39 | pf_nr | 4.42 | 1.71 | 2.6x | – / 1 | 1 / 1 | 4.4e-16 | 7.1e-15 |
| case39 | 39 | pf_fdxb | 6.66 | 2.81 | 2.4x | – / 4 | 1 / 1 | 1.8e-15 | 6.2e-14 |
| case39 | 39 | pf_gs | 159.55 | 11.66 | 13.7x | – / 66 | 1 / 1 | 6.7e-16 | 1.3e-14 |
| case39 | 39 | pf_dc | 1.59 | 1.84 | 0.9x | – / 1 | 1 / 1 | 0.0e+00 | 5.3e-15 |
| case39 | 39 | opf_ac | 427.61 | 49.92 | 8.6x | 16 / 16 | 1 / 1 | 3.1e-15 | 1.4e-13 |
| case39 | 39 | opf_dc | 21.04 | 17.59 | 1.2x | 11 / 11 | 1 / 1 | (2) | 1.5e-14 |
| case57 | 57 | pf_nr | 8.23 | 2.44 | 3.4x | – / 3 | 1 / 1 | 6.2e-15 | 1.7e-13 |
| case57 | 57 | pf_fdxb | 5.31 | 3.23 | 1.6x | – / 7 | 1 / 1 | 7.0e-15 | 6.2e-14 |
| case57 | 57 | pf_gs | 1776.49 | 104.30 | 17.0x | – / 518 | 1 / 1 | 4.4e-16 | 2.5e-14 |
| case57 | 57 | pf_dc | 1.81 | 1.67 | 1.1x | – / 1 | 1 / 1 | 0.0e+00 | 0.0e+00 |
| case57 | 57 | opf_ac | error (1) | 26.94 | | – / 10 | – / 1 | | |
| case57 | 57 | opf_dc | 15.87 | 14.19 | 1.1x | 8 / 8 | 1 / 1 | (2) | 9.1e-14 |
| case89pegase | 89 | pf_nr | 14.22 | 4.36 | 3.3x | – / 5 | 1 / 1 | 2.2e-14 | 9.2e-13 |
| case89pegase | 89 | pf_fdxb | 5.82 | 3.67 | 1.6x | – / 8 | 1 / 1 | 2.8e-14 | 5.9e-13 |
| case89pegase | 89 | pf_gs | 5779.66 | 285.16 | 20.3x | – / 1000 | 0 / 0 | 2.3e-14 | 1.4e-13 |
| case89pegase | 89 | pf_dc | 2.19 | 2.86 | 0.8x | – / 1 | 1 / 1 | 0.0e+00 | 3.6e-15 |
| case89pegase | 89 | opf_ac | 797.57 | 103.84 | 7.7x | 25 / 25 | 1 / 1 | 7.8e-10 | 5.2e-07 |
| case89pegase | 89 | opf_dc | 30.79 | 24.89 | 1.2x | 10 / 10 | 1 / 1 | (2) | 2.3e-05 |
| case118 | 118 | pf_nr | 9.84 | 3.16 | 3.1x | – / 3 | 1 / 1 | 7.8e-16 | 1.8e-13 |
| case118 | 118 | pf_fdxb | 8.97 | 3.87 | 2.3x | – / 8 | 1 / 1 | 7.8e-16 | 1.3e-13 |
| case118 | 118 | pf_gs | 9975.84 | 573.15 | 17.4x | – / 1000 | 0 / 0 | 5.6e-16 | 1.4e-13 |
| case118 | 118 | pf_dc | 2.41 | 2.19 | 1.1x | – / 1 | 1 / 1 | 0.0e+00 | 1.4e-14 |
| case118 | 118 | opf_ac | error (1) | 52.91 | | – / 14 | – / 1 | | |
| case118 | 118 | opf_dc | 29.42 | 23.24 | 1.3x | 11 / 11 | 1 / 1 | (2) | 1.5e-13 |
| case300 | 300 | pf_nr | 19.64 | 7.12 | 2.8x | – / 5 | 1 / 1 | 1.7e-15 | 1.1e-12 |
| case300 | 300 | pf_fdxb | 7.55 | 5.07 | 1.5x | – / 9 | 1 / 1 | 1.2e-14 | 1.0e-12 |
| case300 | 300 | pf_gs | 22051.85 | 1180.79 | 18.7x | – / 1000 | 0 / 0 | 8.9e-16 | 3.6e-13 |
| case300 | 300 | pf_dc | 2.48 | 2.38 | 1.0x | – / 1 | 1 / 1 | 0.0e+00 | 3.7e-14 |
| case300 | 300 | opf_ac | error (1) | 116.80 | | – / 19 | – / 1 | | |
| case300 | 300 | opf_dc | 32.23 | 29.06 | 1.1x | 9 / 9 | 1 / 1 | (2) | 1.3e-11 |
| case1354pegase | 1354 | pf_nr | 37.40 | 19.58 | 1.9x | – / 4 | 1 / 1 | 4.3e-14 | 4.1e-12 |
| case1354pegase | 1354 | pf_fdxb | 16.46 | 11.16 | 1.5x | – / 8 | 1 / 1 | 2.2e-14 | 2.4e-12 |
| case1354pegase | 1354 | pf_dc | 8.08 | 5.05 | 1.6x | – / 1 | 1 / 1 | 0.0e+00 | 5.3e-14 |
| case1354pegase | 1354 | opf_ac | 14437.49 | 848.83 | 17.0x | 34 / 34 | 1 / 1 | 1.3e-13 | 4.2e-11 |
| case1354pegase | 1354 | opf_dc | 291.36 | 232.74 | 1.3x | 11 / 11 | 1 / 1 | (2) | 2.0e-02 |
| case2383wp | 2383 | pf_nr | 85.25 | 43.78 | 1.9x | – / 6 | 1 / 1 | 1.8e-13 | 4.7e-11 |
| case2383wp | 2383 | pf_fdxb | 30.72 | 26.17 | 1.2x | – / 18 | 1 / 1 | 2.1e-13 | 4.6e-11 |
| case2383wp | 2383 | pf_dc | 7.73 | 8.01 | 1.0x | – / 1 | 1 / 1 | 0.0e+00 | 1.9e-12 |
| case2383wp | 2383 | opf_ac | 44676.66 | 1500.90 | 29.8x | 35 / 35 | 1 / 1 | 2.2e-09 | 8.3e-08 |
| case2383wp | 2383 | opf_dc | 2919.54 | 2449.29 | 1.2x | 150 / 150 | 0 / 0 | (2) | 1.0e+01 |

(1) PYPOWER 5.1 raised `ValueError: all the input arrays must have same number of dimensions` in `pips` (see Robustness).

(2) The pypower8 DC OPF sets Vm to 1 p.u. (MATPOWER 8.1); PYPOWER 5.1 keeps the case values. PYPOWER 5.1 power flow results do not report iterations (–).

### Results: PYPOWER 5.1 case files

| case | buses | run | PYPOWER 5.1 (ms) | pypower8 (ms) | speedup | iterations (PYPOWER / pypower8) | success (PYPOWER / pypower8) | max dVm (p.u.) | max dVa (deg) |
|---|---:|---|---:|---:|---:|---|---|---:|---:|
| case9 | 9 | opf_ac | 230.97 | 28.15 | 8.2x | 11 / 11 | 1 / 1 | 4.4e-16 | 2.6e-14 |
| case9 | 9 | opf_dc | 14.76 | 13.27 | 1.1x | 8 / 8 | 1 / 1 | (2) | 8.0e-15 |
| case9 | 9 | pf_nr | 9.07 | 1.98 | 4.6x | – / 4 | 1 / 1 | 2.2e-16 | 3.6e-15 |
| case14 | 14 | opf_ac | 333.56 | 39.77 | 8.4x | 15 / 15 | 1 / 1 | 4.4e-16 | 1.1e-13 |
| case14 | 14 | opf_dc | 18.51 | 14.81 | 1.3x | 11 / 11 | 1 / 1 | (2) | 3.6e-15 |
| case14 | 14 | pf_nr | 5.76 | 1.65 | 3.5x | – / 2 | 1 / 1 | 0.0e+00 | 0.0e+00 |
| case24_ieee_rts | 24 | opf_ac | 288.83 | 40.62 | 7.1x | 13 / 13 | 1 / 1 | 2.0e-15 | 1.8e-13 |
| case24_ieee_rts | 24 | opf_dc | 48.35 | 32.63 | 1.5x | 25 / 25 | 1 / 1 | (2) | 7.5e-14 |
| case24_ieee_rts | 24 | pf_nr | 9.89 | 2.50 | 4.0x | – / 4 | 1 / 1 | 4.4e-16 | 9.1e-14 |
| case30 | 30 | opf_ac | 369.44 | 44.82 | 8.2x | 15 / 15 | 1 / 1 | 4.0e-12 | 1.9e-10 |
| case30 | 30 | opf_dc | 17.84 | 14.85 | 1.2x | 9 / 9 | 1 / 1 | (2) | 1.1e-14 |
| case30 | 30 | pf_nr | 7.79 | 2.18 | 3.6x | – / 3 | 1 / 1 | 1.7e-15 | 1.5e-13 |
| case39 | 39 | opf_ac | 382.20 | 54.27 | 7.0x | 16 / 16 | 1 / 1 | 3.1e-15 | 1.4e-13 |
| case39 | 39 | opf_dc | 22.56 | 17.76 | 1.3x | 11 / 11 | 1 / 1 | (2) | 1.5e-14 |
| case39 | 39 | pf_nr | 4.58 | 1.85 | 2.5x | – / 1 | 1 / 1 | 4.4e-16 | 7.1e-15 |
| case57 | 57 | opf_ac | 392.51 | 58.54 | 6.7x | 15 / 15 | 1 / 1 | 2.4e-15 | 1.8e-13 |
| case57 | 57 | opf_dc | 25.25 | 18.27 | 1.4x | 10 / 10 | 1 / 1 | (2) | 2.8e-14 |
| case57 | 57 | pf_nr | 8.35 | 2.64 | 3.2x | – / 3 | 1 / 1 | 6.2e-15 | 1.7e-13 |
| case118 | 118 | opf_ac | 658.21 | 88.50 | 7.4x | 19 / 19 | 1 / 1 | 9.3e-15 | 6.0e-13 |
| case118 | 118 | opf_dc | 45.26 | 31.20 | 1.5x | 15 / 15 | 1 / 1 | (2) | 6.7e-13 |
| case118 | 118 | pf_nr | 10.73 | 3.93 | 2.7x | – / 3 | 1 / 1 | 7.8e-16 | 1.8e-13 |
| case300 | 300 | opf_ac | 1521.23 | 197.22 | 7.7x | 26 / 26 | 1 / 1 | 6.0e-13 | 6.8e-12 |
| case300 | 300 | opf_dc | 64.41 | 45.48 | 1.4x | 13 / 13 | 1 / 1 | (2) | 3.9e-11 |
| case300 | 300 | pf_nr | 23.17 | 7.17 | 3.2x | – / 5 | 1 / 1 | 1.7e-15 | 1.1e-12 |

(2) The pypower8 DC OPF sets Vm to 1 p.u. (MATPOWER 8.1); PYPOWER 5.1 keeps the case values. PYPOWER 5.1 power flow results do not report iterations (–).

### Where the time goes

- Newton power flow: pypower8 builds the Jacobian structure once from the
  Ybus pattern and fills its values by one gather per iteration, and
  factors with SuperLU using minimum degree ordering on A'+A. PYPOWER
  builds four sparse blocks and stacks them every iteration and solves with
  `spsolve`'s default ordering.
- Gauss-Seidel: pypower8 reads the CSR rows of Ybus directly instead of
  slicing a sparse matrix for every bus in every sweep.
- AC OPF: pypower8 evaluates the constraints, their Jacobian, and the
  Lagrangian Hessian on fixed sparse templates filled with `bincount`,
  using closed-form branch flow derivatives; PYPOWER builds and multiplies
  dozens of sparse matrices per iteration. The KKT solve dominates on the
  largest cases.
- DC power flow and DC OPF: the time is mostly case conversion (`ext2int`,
  `int2ext`) and OPF model setup, which are still PYPOWER code. These are
  the next candidates for speed work (see `../../TODO.md`). Issue #7 removed
  the largest part of the DC OPF setup time (see below).

### Robustness

PYPOWER 5.1 raises `ValueError` in `pips` on the AC OPF when no branch has
a flow limit (all `RATE_A` zero), because the empty nonlinear inequality
array is two-dimensional and cannot be stacked with the linear
inequalities. pypower8 builds the constraints with consistent shapes and
solves these cases (validated against MATPOWER above).

PYPOWER 5.1 bugs that change results without an error, fixed in pypower8
and covered by `../_test`:

- Integer case arrays are not converted to float, so computed values
  written back into them are truncated (for example `Qg` split among
  generators).
- User cost parameters `fparm` are stored under the key `"name"` instead
  of the cost set name and dropped, so dead zones and shifts are ignored.
- Sparse user constraint (`A`) and cost (`N`) matrices are not reordered
  when generators are reordered, so costs apply to the wrong generators.

## Speed changes of issue #7

Issue #7 changed five things, without changing any result beyond rounding:

1. `opf_model.linear_constraints` assembles the linear constraint matrix in
   COO form instead of dense blocks assigned into a `lil_matrix`.
2. `pips` assembles the KKT matrix on a sparsity pattern computed at the
   first iteration and fills it with `bincount` (`pips._KKTPattern`), instead
   of forming `Lxx + dh diag(w) dh'` with sparse products and converting a
   COO matrix every iteration. The pattern is rebuilt if the patterns of
   `Lxx` or the constraint Jacobians change.
3. `_acopf` returns the constraint Jacobians in the CSC form `pips` uses,
   `pips` keeps the transposed linear constraint matrices, and `np.r_` is
   replaced by `np.concatenate` in the iteration loop.
4. `ext2int`, `int2ext`, and `dcopf_solver` copy the case with `copy_case`
   instead of `deepcopy`.
5. `makeB` builds B' and B'' from the branch admittances directly instead
   of calling `makeYbus` on two modified copies of the case (the matrices
   are bit-identical).

Procedure: the commit before the change (`bd56157`) and the change were
installed in two virtual environments on the same machine (Python 3.12.13,
numpy 2.5.3, scipy 1.18.1, x86_64 Linux, 4 CPUs) and timed alternately, two
rounds each, with the procedure of `benchmark.py` (warm runs, printing off,
median of at least 3 runs and about 0.7 s); the table gives the smaller of
the two medians. Differences under about 10% are within the timing noise of
this machine.

| case | run | before (ms) | after (ms) | speedup | iterations before / after |
|---|---|---:|---:|---:|---|
| case9 | pf_nr | 1.32 | 1.32 | 1.00x | 4 / 4 |
| case9 | pf_fdxb | 1.70 | 1.51 | 1.12x | 6 / 6 |
| case9 | pf_dc | 0.83 | 0.81 | 1.02x | 1 / 1 |
| case9 | opf_ac | 17.74 | 10.38 | 1.71x | 11 / 11 |
| case9 | opf_dc | 7.55 | 5.12 | 1.48x | 8 / 8 |
| case30 | pf_nr | 1.50 | 1.44 | 1.04x | 3 / 3 |
| case30 | pf_fdxb | 2.07 | 1.79 | 1.15x | 11 / 11 |
| case30 | pf_dc | 0.92 | 0.88 | 1.05x | 1 / 1 |
| case30 | opf_ac | 29.19 | 18.31 | 1.59x | 15 / 15 |
| case30 | opf_dc | 9.61 | 6.43 | 1.49x | 9 / 9 |
| case118 | pf_nr | 2.39 | 2.35 | 1.02x | 3 / 3 |
| case118 | pf_fdxb | 2.58 | 2.19 | 1.18x | 8 / 8 |
| case118 | pf_dc | 1.34 | 1.18 | 1.13x | 1 / 1 |
| case118 | opf_ac | 37.42 | 28.81 | 1.30x | 14 / 14 |
| case118 | opf_dc | 15.23 | 10.84 | 1.40x | 11 / 11 |
| case300 | pf_nr | 5.66 | 4.91 | 1.15x | 5 / 5 |
| case300 | pf_fdxb | 3.58 | 3.13 | 1.14x | 9 / 9 |
| case300 | pf_dc | 1.74 | 1.62 | 1.07x | 1 / 1 |
| case300 | opf_ac | 81.09 | 66.33 | 1.22x | 19 / 19 |
| case300 | opf_dc | 19.64 | 13.92 | 1.41x | 9 / 9 |
| case1354pegase | pf_nr | 14.24 | 13.37 | 1.07x | 4 / 4 |
| case1354pegase | pf_fdxb | 7.66 | 7.45 | 1.03x | 8 / 8 |
| case1354pegase | pf_dc | 3.78 | 3.86 | 0.98x | 1 / 1 |
| case1354pegase | opf_ac | 553.73 | 509.48 | 1.09x | 34 / 34 |
| case1354pegase | opf_dc | 152.41 | 58.06 | 2.63x | 11 / 11 |
| case2383wp | pf_nr | 28.53 | 30.72 | 0.93x | 6 / 6 |
| case2383wp | pf_fdxb | 16.57 | 16.23 | 1.02x | 18 / 18 |
| case2383wp | pf_dc | 5.47 | 5.94 | 0.92x | 1 / 1 |
| case2383wp | opf_ac | 1178.14 | 1049.99 | 1.12x | 35 / 35 |

The AC OPF is 1.1 to 1.7 times faster (more on small cases, where the
per-iteration overhead dominates; on the largest cases the KKT
factorization takes most of the time and is unchanged), the DC OPF 1.4 to
2.6 times, and the fast-decoupled power flow 1.0 to 1.2 times. The Newton
and DC power flow times do not change beyond the noise: the deep-copy
change (4) saves about 0.03 ms on `case118`. The `case2383wp` DC OPF, which
fails in MATPOWER 8.1 and pypower8, is left out of the table (see
[Results](#results)).

## References

1. R. D. Zimmerman, C. E. Murillo-Sanchez, and R. J. Thomas, "MATPOWER:
   Steady-State Operations, Planning and Analysis Tools for Power Systems
   Research and Education," IEEE Transactions on Power Systems, vol. 26,
   no. 1, pp. 12-19, Feb. 2011.
2. R. D. Zimmerman and C. E. Murillo-Sanchez, MATPOWER User's Manual,
   Version 8.1, 2025. https://matpower.org/docs/MATPOWER-manual-8.1.pdf
3. H. Wang, C. E. Murillo-Sanchez, R. D. Zimmerman, and R. J. Thomas, "On
   Computational Issues of Market-Based Optimal Power Flow," IEEE
   Transactions on Power Systems, vol. 22, no. 3, pp. 1185-1193, Aug. 2007
   (MIPS).
4. R. Lincoln, PYPOWER 5.1.16, https://github.com/rwl/PYPOWER.
