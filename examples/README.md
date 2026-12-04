# Examples

## Public Models

`pypower8` reads MATPOWER case files (`.m`, `.m.gz`), MATLAB data files
(`.mat`), and PYPOWER case modules (`.py`), so the public MATPOWER and
PYPOWER case libraries listed below can be used without conversion.
`loadcase` reads local files only: download a case first, then run it.

    curl -LO https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case14_ieee.m
    pypower8 opf pglib_opf_case14_ieee.m -q

outputs

    pglib_opf_case14_ieee.m opf: converged in 12 iterations, f = 2178.08, 0.036 s

Options go after the case name, e.g.

    pypower8 pf case16am.m -q -O PF_ALG=ZG

In Python

    from pypower8.loadcase import loadcase
    from pypower8.runpf import runpf
    from pypower8.ppoption import ppoption

    results, success = runpf(loadcase("case_ACTIVSg2000.m"), ppoption(VERBOSE=0, OUT_ALL=0))

### Sources

| Source | Format | Cases | Use | License |
|---|---|--:|---|---|
| [MATPOWER `data/`](https://github.com/MATPOWER/matpower/tree/master/data) | `.m` | 79 | power flow and OPF test cases, IEEE, PEGASE, RTE, Polish, TAMU synthetic (ACTIVSg), distribution feeders | see each file header and the [MATPOWER license](https://github.com/MATPOWER/matpower/blob/master/LICENSE) |
| [PGLib-OPF](https://github.com/power-grid-lib/pglib-opf) | `.m` | 66 base, 66 `api`, 66 `sad` | AC OPF benchmarks (IEEE PES task force); `api` raises loads, `sad` tightens angle limits | CC BY 4.0 |
| [PYPOWER](https://github.com/rwl/PYPOWER/tree/master/pypower) | `.py` | 14 | the PYPOWER 5.1 cases (most also ship with `pypower8`) | see the repository |
| [PowerModels.jl test data](https://github.com/lanl-ansi/PowerModels.jl/tree/master/test/data/matpower) | `.m` | 26 | small cases for PowerModels.jl tests; many add fields `pypower8` ignores (storage, switches, DC lines, `ne_branch`) | see the repository |
| [RTS-GMLC](https://github.com/GridMod/RTS-GMLC/tree/master/RTS_Data/FormattedData/MATPOWER) | `.m` | 1 | [`RTS_GMLC.m`](https://raw.githubusercontent.com/GridMod/RTS-GMLC/master/RTS_Data/FormattedData/MATPOWER/RTS_GMLC.m), 73 buses (also in MATPOWER as `case_RTS_GMLC.m`) | see the repository |
| [Texas A&M Electric Grid Test Case Repository](https://electricgrids.engr.tamu.edu/) | zip with `.m` among other formats | many | synthetic grids, e.g. [Texas 6716-bus](https://electricgrids.engr.tamu.edu/texas7k/), [EPIGRIDS Texas 7336-bus](https://electricgrids.engr.tamu.edu/electric-grid-test-cases/EPIGRIDS-Texas/), [Memphis 2026](https://electricgrids.engr.tamu.edu/memphis2026); not tested here except the ACTIVSg cases copied into MATPOWER | free for commercial and non-commercial use; see each case page |

### Test results

Each case below was downloaded on 2026-12-04 and run with `pypower8`
default options (Newton power flow, MIPS AC OPF) and a 300 s limit per case.
Tested commits: MATPOWER `b6c85b0`, PGLib-OPF `dc6be4b` (v23.07), PYPOWER
`c7f1cf5`, PowerModels.jl `a4dc996`, RTS-GMLC `3ece0d3`. The URLs follow the
`master` branch, so a later version of a file may differ from the one tested.

- MATPOWER: all 79 cases load; the power flow converges for 78. `case16am`
  (a radial feeder) converges with `PF_ALG=ZG`.
- PGLib-OPF: all base cases load. Their generator set points come from an
  OPF, not a power flow, so the AC OPF result is shown. The AC OPF converges
  for 44 of the 60 cases up to 10,480 buses; with default options it does
  not converge for the six RTE, three PEGASE, two SDET, two GOC, and one
  SNEM case.
  All 131 `api` and `sad` files that finished load; these stressed cases are
  for OPF, and the power flow from their set points converges for 62.
- PYPOWER: all 14 load; the power flow converges for all but `case9target`.
- PowerModels.jl: all 26 load. `case5.m` has a bus of type 0, which
  `ext2int` rejects; the power flow does not converge for five others
  (`case3_tnep`, `case5_db`, `case5_sw`, `case5_sw_nb`, `case7_tplgy`),
  which carry test-specific data for switching, topology, and expansion
  studies.
- RTS-GMLC: loads and converges (73 buses, 158 generators, 120 branches).

#### MATPOWER

| Case | Buses | Gens | Branches | pypower8 result |
|---|--:|--:|--:|---|
| [`case4_dist.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case4_dist.m) | 4 | 2 | 3 | PF converged |
| [`case4gs.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case4gs.m) | 4 | 2 | 4 | PF converged |
| [`case5.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case5.m) | 5 | 5 | 6 | PF converged |
| [`case6ww.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case6ww.m) | 6 | 3 | 11 | PF converged |
| [`case9.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case9.m) | 9 | 3 | 9 | PF converged |
| [`case9Q.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case9Q.m) | 9 | 3 | 9 | PF converged |
| [`case9target.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case9target.m) | 9 | 3 | 9 | PF converged |
| [`case10ba.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case10ba.m) | 10 | 1 | 9 | PF converged |
| [`case11kundur.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case11kundur.m) | 11 | 4 | 12 | PF converged |
| [`case12da.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case12da.m) | 12 | 1 | 11 | PF converged |
| [`case14.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case14.m) | 14 | 5 | 20 | PF converged |
| [`case15da.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case15da.m) | 15 | 1 | 14 | PF converged |
| [`case15nbr.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case15nbr.m) | 15 | 1 | 14 | PF converged |
| [`case16am.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case16am.m) | 15 | 1 | 14 | PF did not converge with Newton; converges with `PF_ALG=ZG` |
| [`case16ci.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case16ci.m) | 16 | 3 | 16 | PF converged |
| [`case17me.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case17me.m) | 17 | 1 | 16 | PF converged |
| [`case18.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case18.m) | 18 | 1 | 17 | PF converged |
| [`case18nbr.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case18nbr.m) | 18 | 1 | 17 | PF converged |
| [`case22.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case22.m) | 22 | 1 | 21 | PF converged |
| [`case24_ieee_rts.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case24_ieee_rts.m) | 24 | 33 | 38 | PF converged |
| [`case28da.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case28da.m) | 28 | 1 | 27 | PF converged |
| [`case30.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case30.m) | 30 | 6 | 41 | PF converged |
| [`case30Q.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case30Q.m) | 30 | 6 | 41 | PF converged |
| [`case30pwl.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case30pwl.m) | 30 | 6 | 41 | PF converged |
| [`case_ieee30.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case_ieee30.m) | 30 | 6 | 41 | PF converged |
| [`case33bw.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case33bw.m) | 33 | 1 | 37 | PF converged |
| [`case33mg.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case33mg.m) | 33 | 1 | 37 | PF converged |
| [`case34sa.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case34sa.m) | 34 | 1 | 33 | PF converged |
| [`case38si.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case38si.m) | 38 | 1 | 37 | PF converged |
| [`case39.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case39.m) | 39 | 10 | 46 | PF converged |
| [`case51ga.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case51ga.m) | 51 | 1 | 50 | PF converged |
| [`case51he.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case51he.m) | 51 | 1 | 50 | PF converged |
| [`case57.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case57.m) | 57 | 7 | 80 | PF converged |
| [`case59.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case59.m) | 59 | 19 | 138 | PF converged |
| [`case60nordic.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case60nordic.m) | 60 | 23 | 88 | PF converged |
| [`case69.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case69.m) | 69 | 1 | 68 | PF converged |
| [`case70da.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case70da.m) | 70 | 2 | 76 | PF converged |
| [`case_RTS_GMLC.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case_RTS_GMLC.m) | 73 | 158 | 120 | PF converged |
| [`case74ds.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case74ds.m) | 74 | 1 | 73 | PF converged |
| [`case85.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case85.m) | 85 | 1 | 84 | PF converged |
| [`case89pegase.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case89pegase.m) | 89 | 12 | 210 | PF converged |
| [`case94pi.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case94pi.m) | 94 | 1 | 93 | PF converged |
| [`case118.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case118.m) | 118 | 54 | 186 | PF converged |
| [`case118zh.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case118zh.m) | 118 | 1 | 132 | PF converged |
| [`case136ma.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case136ma.m) | 136 | 1 | 156 | PF converged |
| [`case141.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case141.m) | 141 | 1 | 140 | PF converged |
| [`case145.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case145.m) | 145 | 50 | 453 | PF converged |
| [`case_ACTIVSg200.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case_ACTIVSg200.m) | 200 | 49 | 245 | PF converged |
| [`case300.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case300.m) | 300 | 69 | 411 | PF converged |
| [`case_ACTIVSg500.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case_ACTIVSg500.m) | 500 | 90 | 597 | PF converged |
| [`case533mt_hi.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case533mt_hi.m) | 533 | 1 | 577 | PF converged |
| [`case533mt_lo.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case533mt_lo.m) | 533 | 1 | 577 | PF converged |
| [`case1197.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case1197.m) | 1197 | 1 | 1196 | PF converged |
| [`case1354pegase.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case1354pegase.m) | 1354 | 260 | 1991 | PF converged |
| [`case1888rte.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case1888rte.m) | 1888 | 298 | 2531 | PF converged |
| [`case1951rte.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case1951rte.m) | 1951 | 392 | 2596 | PF converged |
| [`case_ACTIVSg2000.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case_ACTIVSg2000.m) | 2000 | 544 | 3206 | PF converged |
| [`case2383wp.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case2383wp.m) | 2383 | 327 | 2896 | PF converged |
| [`case2736sp.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case2736sp.m) | 2736 | 420 | 3504 | PF converged |
| [`case2737sop.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case2737sop.m) | 2737 | 399 | 3506 | PF converged |
| [`case2746wop.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case2746wop.m) | 2746 | 514 | 3514 | PF converged |
| [`case2746wp.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case2746wp.m) | 2746 | 520 | 3514 | PF converged |
| [`case2848rte.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case2848rte.m) | 2848 | 548 | 3776 | PF converged |
| [`case2868rte.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case2868rte.m) | 2868 | 600 | 3808 | PF converged |
| [`case2869pegase.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case2869pegase.m) | 2869 | 510 | 4582 | PF converged |
| [`case3012wp.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case3012wp.m) | 3012 | 502 | 3572 | PF converged |
| [`case3120sp.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case3120sp.m) | 3120 | 505 | 3693 | PF converged |
| [`case3375wp.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case3375wp.m) | 3374 | 596 | 4161 | PF converged |
| [`case6468rte.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case6468rte.m) | 6468 | 1296 | 9000 | PF converged |
| [`case6470rte.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case6470rte.m) | 6470 | 1331 | 9005 | PF converged |
| [`case6495rte.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case6495rte.m) | 6495 | 1373 | 9019 | PF converged |
| [`case6515rte.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case6515rte.m) | 6515 | 1389 | 9037 | PF converged |
| [`case8387pegase.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case8387pegase.m) | 8387 | 1865 | 14561 | PF converged |
| [`case9241pegase.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case9241pegase.m) | 9241 | 1445 | 16049 | PF converged |
| [`case_ACTIVSg10k.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case_ACTIVSg10k.m) | 10000 | 2485 | 12706 | PF converged |
| [`case13659pegase.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case13659pegase.m) | 13659 | 4092 | 20467 | PF converged |
| [`case_ACTIVSg25k.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case_ACTIVSg25k.m) | 25000 | 4834 | 32230 | PF converged |
| [`case_ACTIVSg70k.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case_ACTIVSg70k.m) | 70000 | 10390 | 88207 | PF converged |
| [`case_SyntheticUSA.m`](https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case_SyntheticUSA.m) | 82000 | 13419 | 104121 | PF converged |

#### PGLib-OPF

| Case | Buses | Gens | Branches | Variants | pypower8 AC OPF result |
|---|--:|--:|--:|---|---|
| [`pglib_opf_case3_lmbd.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case3_lmbd.m) | 3 | 3 | 3 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case3_lmbd__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case3_lmbd__sad.m) | OPF converged |
| [`pglib_opf_case5_pjm.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case5_pjm.m) | 5 | 5 | 6 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case5_pjm__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case5_pjm__sad.m) | OPF converged |
| [`pglib_opf_case14_ieee.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case14_ieee.m) | 14 | 5 | 20 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case14_ieee__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case14_ieee__sad.m) | OPF converged |
| [`pglib_opf_case24_ieee_rts.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case24_ieee_rts.m) | 24 | 33 | 38 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case24_ieee_rts__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case24_ieee_rts__sad.m) | OPF converged |
| [`pglib_opf_case30_as.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case30_as.m) | 30 | 6 | 41 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case30_as__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case30_as__sad.m) | OPF converged |
| [`pglib_opf_case30_ieee.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case30_ieee.m) | 30 | 6 | 41 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case30_ieee__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case30_ieee__sad.m) | OPF converged |
| [`pglib_opf_case39_epri.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case39_epri.m) | 39 | 10 | 46 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case39_epri__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case39_epri__sad.m) | OPF converged |
| [`pglib_opf_case57_ieee.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case57_ieee.m) | 57 | 7 | 80 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case57_ieee__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case57_ieee__sad.m) | OPF converged |
| [`pglib_opf_case60_c.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case60_c.m) | 60 | 23 | 88 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case60_c__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case60_c__sad.m) | OPF converged |
| [`pglib_opf_case73_ieee_rts.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case73_ieee_rts.m) | 73 | 99 | 120 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case73_ieee_rts__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case73_ieee_rts__sad.m) | OPF converged |
| [`pglib_opf_case89_pegase.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case89_pegase.m) | 89 | 12 | 210 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case89_pegase__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case89_pegase__sad.m) | OPF converged |
| [`pglib_opf_case118_ieee.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case118_ieee.m) | 118 | 54 | 186 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case118_ieee__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case118_ieee__sad.m) | OPF converged |
| [`pglib_opf_case162_ieee_dtc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case162_ieee_dtc.m) | 162 | 12 | 284 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case162_ieee_dtc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case162_ieee_dtc__sad.m) | OPF converged |
| [`pglib_opf_case179_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case179_goc.m) | 179 | 29 | 263 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case179_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case179_goc__sad.m) | OPF did not converge |
| [`pglib_opf_case197_snem.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case197_snem.m) | 197 | 35 | 286 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case197_snem__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case197_snem__sad.m) | OPF converged |
| [`pglib_opf_case200_activ.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case200_activ.m) | 200 | 49 | 245 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case200_activ__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case200_activ__sad.m) | OPF converged |
| [`pglib_opf_case240_pserc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case240_pserc.m) | 240 | 143 | 448 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case240_pserc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case240_pserc__sad.m) | OPF converged |
| [`pglib_opf_case300_ieee.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case300_ieee.m) | 300 | 69 | 411 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case300_ieee__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case300_ieee__sad.m) | OPF converged |
| [`pglib_opf_case500_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case500_goc.m) | 500 | 224 | 733 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case500_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case500_goc__sad.m) | OPF converged |
| [`pglib_opf_case588_sdet.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case588_sdet.m) | 588 | 167 | 686 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case588_sdet__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case588_sdet__sad.m) | OPF converged |
| [`pglib_opf_case793_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case793_goc.m) | 793 | 214 | 913 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case793_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case793_goc__sad.m) | OPF converged |
| [`pglib_opf_case1354_pegase.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case1354_pegase.m) | 1354 | 260 | 1991 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case1354_pegase__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case1354_pegase__sad.m) | OPF converged |
| [`pglib_opf_case1803_snem.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case1803_snem.m) | 1803 | 230 | 2795 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case1803_snem__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case1803_snem__sad.m) | OPF did not converge |
| [`pglib_opf_case1888_rte.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case1888_rte.m) | 1888 | 297 | 2531 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case1888_rte__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case1888_rte__sad.m) | OPF did not converge |
| [`pglib_opf_case1951_rte.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case1951_rte.m) | 1951 | 391 | 2596 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case1951_rte__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case1951_rte__sad.m) | OPF did not converge |
| [`pglib_opf_case2000_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2000_goc.m) | 2000 | 384 | 3639 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2000_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2000_goc__sad.m) | OPF converged |
| [`pglib_opf_case2312_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2312_goc.m) | 2312 | 444 | 3013 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2312_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2312_goc__sad.m) | OPF converged |
| [`pglib_opf_case2383wp_k.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2383wp_k.m) | 2383 | 327 | 2896 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2383wp_k__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2383wp_k__sad.m) | OPF converged |
| [`pglib_opf_case2736sp_k.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2736sp_k.m) | 2736 | 420 | 3504 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2736sp_k__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2736sp_k__sad.m) | OPF converged |
| [`pglib_opf_case2737sop_k.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2737sop_k.m) | 2737 | 399 | 3506 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2737sop_k__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2737sop_k__sad.m) | OPF converged |
| [`pglib_opf_case2742_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2742_goc.m) | 2742 | 182 | 4673 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2742_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2742_goc__sad.m) | OPF did not converge |
| [`pglib_opf_case2746wop_k.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2746wop_k.m) | 2746 | 514 | 3514 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2746wop_k__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2746wop_k__sad.m) | OPF converged |
| [`pglib_opf_case2746wp_k.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2746wp_k.m) | 2746 | 520 | 3514 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2746wp_k__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2746wp_k__sad.m) | OPF converged |
| [`pglib_opf_case2848_rte.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2848_rte.m) | 2848 | 547 | 3776 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2848_rte__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2848_rte__sad.m) | OPF did not converge |
| [`pglib_opf_case2853_sdet.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2853_sdet.m) | 2853 | 946 | 3921 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2853_sdet__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2853_sdet__sad.m) | OPF did not converge |
| [`pglib_opf_case2868_rte.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2868_rte.m) | 2868 | 599 | 3808 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2868_rte__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2868_rte__sad.m) | OPF did not converge |
| [`pglib_opf_case2869_pegase.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case2869_pegase.m) | 2869 | 510 | 4582 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case2869_pegase__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case2869_pegase__sad.m) | OPF did not converge |
| [`pglib_opf_case3012wp_k.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case3012wp_k.m) | 3012 | 502 | 3572 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case3012wp_k__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case3012wp_k__sad.m) | OPF converged |
| [`pglib_opf_case3022_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case3022_goc.m) | 3022 | 637 | 4135 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case3022_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case3022_goc__sad.m) | OPF converged |
| [`pglib_opf_case3120sp_k.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case3120sp_k.m) | 3120 | 505 | 3693 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case3120sp_k__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case3120sp_k__sad.m) | OPF converged |
| [`pglib_opf_case3375wp_k.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case3375wp_k.m) | 3374 | 596 | 4161 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case3375wp_k__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case3375wp_k__sad.m) | OPF converged |
| [`pglib_opf_case3970_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case3970_goc.m) | 3970 | 383 | 6641 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case3970_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case3970_goc__sad.m) | OPF converged |
| [`pglib_opf_case4020_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case4020_goc.m) | 4020 | 352 | 6988 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case4020_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case4020_goc__sad.m) | OPF converged |
| [`pglib_opf_case4601_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case4601_goc.m) | 4601 | 408 | 7199 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case4601_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case4601_goc__sad.m) | OPF converged |
| [`pglib_opf_case4619_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case4619_goc.m) | 4619 | 347 | 8150 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case4619_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case4619_goc__sad.m) | OPF converged |
| [`pglib_opf_case4661_sdet.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case4661_sdet.m) | 4661 | 1176 | 5997 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case4661_sdet__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case4661_sdet__sad.m) | OPF did not converge |
| [`pglib_opf_case4837_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case4837_goc.m) | 4837 | 332 | 7765 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case4837_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case4837_goc__sad.m) | OPF converged |
| [`pglib_opf_case4917_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case4917_goc.m) | 4917 | 1349 | 6726 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case4917_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case4917_goc__sad.m) | OPF converged |
| [`pglib_opf_case5658_epigrids.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case5658_epigrids.m) | 5658 | 474 | 9078 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case5658_epigrids__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case5658_epigrids__sad.m) | OPF converged |
| [`pglib_opf_case6468_rte.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case6468_rte.m) | 6468 | 1295 | 9000 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case6468_rte__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case6468_rte__sad.m) | OPF did not converge |
| [`pglib_opf_case6470_rte.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case6470_rte.m) | 6470 | 1330 | 9005 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case6470_rte__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case6470_rte__sad.m) | OPF did not converge |
| [`pglib_opf_case6495_rte.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case6495_rte.m) | 6495 | 1372 | 9019 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case6495_rte__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case6495_rte__sad.m) | OPF did not converge |
| [`pglib_opf_case6515_rte.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case6515_rte.m) | 6515 | 1388 | 9037 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case6515_rte__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case6515_rte__sad.m) | OPF did not converge |
| [`pglib_opf_case7336_epigrids.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case7336_epigrids.m) | 7336 | 686 | 11521 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case7336_epigrids__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case7336_epigrids__sad.m) | OPF converged |
| [`pglib_opf_case8387_pegase.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case8387_pegase.m) | 8387 | 1865 | 14561 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case8387_pegase__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case8387_pegase__sad.m) | OPF did not converge |
| [`pglib_opf_case9241_pegase.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case9241_pegase.m) | 9241 | 1445 | 16049 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case9241_pegase__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case9241_pegase__sad.m) | OPF did not converge |
| [`pglib_opf_case9591_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case9591_goc.m) | 9591 | 365 | 15915 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case9591_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case9591_goc__sad.m) | OPF converged |
| [`pglib_opf_case10000_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case10000_goc.m) | 10000 | 2089 | 13193 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case10000_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case10000_goc__sad.m) | OPF converged |
| [`pglib_opf_case10192_epigrids.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case10192_epigrids.m) | 10192 | 722 | 17043 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case10192_epigrids__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case10192_epigrids__sad.m) | OPF converged |
| [`pglib_opf_case10480_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case10480_goc.m) | 10480 | 777 | 18559 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case10480_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case10480_goc__sad.m) | OPF converged |
| [`pglib_opf_case13659_pegase.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case13659_pegase.m) | 13659 | 4092 | 20467 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case13659_pegase__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case13659_pegase__sad.m) | OPF not run (over 12,000 buses) |
| [`pglib_opf_case19402_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case19402_goc.m) | 19402 | 971 | 34704 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case19402_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case19402_goc__sad.m) | OPF not run (over 12,000 buses) |
| [`pglib_opf_case20758_epigrids.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case20758_epigrids.m) | 20758 | 2250 | 33368 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case20758_epigrids__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case20758_epigrids__sad.m) | OPF not run (over 12,000 buses) |
| [`pglib_opf_case24464_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case24464_goc.m) | 24464 | 1591 | 37816 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case24464_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case24464_goc__sad.m) | OPF not run (over 12,000 buses) |
| [`pglib_opf_case30000_goc.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case30000_goc.m) | 30000 | 3526 | 35393 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case30000_goc__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case30000_goc__sad.m) | OPF not run (over 12,000 buses) |
| [`pglib_opf_case78484_epigrids.m`](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/pglib_opf_case78484_epigrids.m) | 78484 | 6873 | 126146 | [api](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/api/pglib_opf_case78484_epigrids__api.m), [sad](https://raw.githubusercontent.com/power-grid-lib/pglib-opf/master/sad/pglib_opf_case78484_epigrids__sad.m) | OPF not run (over 12,000 buses) |

#### Other sources

##### PYPOWER

| Case | Buses | pypower8 result |
|---|--:|---|
| [`case4gs.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case4gs.py) | 4 | PF converged |
| [`case6ww.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case6ww.py) | 6 | PF converged |
| [`case9.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case9.py) | 9 | PF converged |
| [`case9Q.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case9Q.py) | 9 | PF converged |
| [`case9target.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case9target.py) | 9 | PF did not converge (target case for `runpf` continuation examples) |
| [`case14.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case14.py) | 14 | PF converged |
| [`case24_ieee_rts.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case24_ieee_rts.py) | 24 | PF converged |
| [`case30.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case30.py) | 30 | PF converged |
| [`case30Q.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case30Q.py) | 30 | PF converged |
| [`case30pwl.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case30pwl.py) | 30 | PF converged |
| [`case39.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case39.py) | 39 | PF converged |
| [`case57.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case57.py) | 57 | PF converged |
| [`case118.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case118.py) | 118 | PF converged |
| [`case300.py`](https://raw.githubusercontent.com/rwl/PYPOWER/master/pypower/case300.py) | 300 | PF converged |

##### PowerModels.jl

| Case | Buses | pypower8 result |
|---|--:|---|
| [`case2.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case2.m) | 2 | PF converged |
| [`case3.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case3.m) | 3 | PF converged |
| [`case3_oltc_pst.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case3_oltc_pst.m) | 3 | PF converged |
| [`case3_tnep.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case3_tnep.m) | 3 | PF did not converge |
| [`frankenstein_00.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/frankenstein_00.m) | 4 | PF converged |
| [`case5.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5.m) | 5 | load OK; bus 3 has `BUS_TYPE` 0, so `ext2int` stops (its error message raises `TypeError`) |
| [`case5_asym.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_asym.m) | 5 | PF converged |
| [`case5_clm.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_clm.m) | 5 | PF converged |
| [`case5_db.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_db.m) | 5 | PF did not converge |
| [`case5_dc.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_dc.m) | 5 | PF converged |
| [`case5_gap.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_gap.m) | 5 | PF converged |
| [`case5_npg.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_npg.m) | 5 | PF converged |
| [`case5_pwlc.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_pwlc.m) | 5 | PF converged |
| [`case5_strg.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_strg.m) | 5 | PF converged |
| [`case5_sw.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_sw.m) | 5 | PF did not converge |
| [`case5_tnep.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_tnep.m) | 5 | PF converged |
| [`case5_uc.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_uc.m) | 5 | PF converged |
| [`case5_uc_strg.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_uc_strg.m) | 5 | PF converged |
| [`case5_ext.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_ext.m) | 6 | PF converged |
| [`case6.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case6.m) | 6 | PF converged |
| [`case7_tplgy.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case7_tplgy.m) | 7 | PF did not converge |
| [`case9.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case9.m) | 9 | PF converged |
| [`case14.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case14.m) | 14 | PF converged |
| [`case5_sw_nb.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case5_sw_nb.m) | 19 | PF did not converge |
| [`case24.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case24.m) | 24 | PF converged |
| [`case30.m`](https://raw.githubusercontent.com/lanl-ansi/PowerModels.jl/master/test/data/matpower/case30.m) | 30 | PF converged |

##### RTS-GMLC

| Case | Buses | pypower8 result |
|---|--:|---|
| [`RTS_GMLC.m`](https://raw.githubusercontent.com/GridMod/RTS-GMLC/master/RTS_Data/FormattedData/MATPOWER/RTS_GMLC.m) | 73 | PF converged |
