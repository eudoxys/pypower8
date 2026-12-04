Testing
-------

From the repository root:

	python3 -m venv .venv
	. .venv/bin/activate
	python3 -m pip install --upgrade pip
	pip install -e . pytest
	pytest

No credentials or downloads are needed. The whole suite runs in about 5
seconds.

Environment variables: none (`PYPOWER8_CACHEDIR` is accepted by
`conftest.py` but pypower8 caches nothing).

test_cli.py
-----------

The package imports and reports a version; the CLI handles `--help`,
`--version`, unknown commands and cases, bad options, the one-line summary
(`-q`), `-O NAME=VALUE` options, and writes the report to a file (`-o`).

	pytest pypower8/_test/test_cli.py

test_pf_matpower.py
-------------------

Port of MATPOWER 8.1 `t_pf_ac.m` and `t_pf_dc.m` on `data/t_case9_pf.m`
and `case14`, for each of the 11 AC algorithms (`NR`, `NR-SP`, `NR-SC`,
`NR-SH`, `NR-IP`, `NR-IC`, `NR-IH`, `FDXB`, `FDBX`, `GS`, `ZG`): agreement
with the MATPOWER solutions `soln9_pf` and `soln9_pf_vg`, splitting `Qg`
among several generators at a bus, Q limit enforcement (`ENFORCE_Q_LIMS` 1
and 2) with MATPOWER's expected values, islands, all buses isolated, and
the DC power flow (`soln9_dcpf`). Tolerances are MATPOWER's.

	pytest pypower8/_test/test_pf_matpower.py

test_opf_matpower.py
--------------------

Port of parts of MATPOWER 8.1 `t_opf_mips.m` and `t_opf_dc_mips.m` on
`data/t_case9_opf.m`: the AC OPF with and without MIPS step control,
single-block piecewise linear cost, real power flow limits, generalized
quadratic cost (`N`, `fparm`, `H`, `Cw`), legacy user cost with and without
a dead zone, angle difference limits (`t_case9_opfv2.m`), `OPF_USE_VG` 1
and 0.9, high-degree polynomial `Pg` and `Qg` costs, and the DC OPF.
Values, multipliers, and tolerances are MATPOWER's.

Not ported: the current balance and cartesian OPF formulations, the `P^2`
flow limit, user nonlinear constraints, and PARDISO, which pypower8 does
not provide.

	pytest pypower8/_test/test_opf_matpower.py

test_compat.py
--------------

API compatibility with PYPOWER 5.1.16 as vendored in `arras`: every module
of `arras._pypower` exists in pypower8; every function accepts the same
positional and keyword calls (same names and order, defaults kept, new
parameters have defaults); `idx_*` constants are unchanged; and the
`runpf`/`runopf` result dicts and `ppoption` have every PYPOWER key. The
reference is `data/pypower516_api.json` and `data/pypower516_results.json`,
so arras is not needed.

	pytest pypower8/_test/test_compat.py

test_dcline.py
--------------

Port of MATPOWER 8.1 `t_dcline.m` on `data/t_case9_dcline.m` and
`data/case9.m`: AC and DC OPF with DC lines (flows, voltages, and
multipliers), AC and DC power flow with DC lines and with equivalent bus
injections, polynomial and piecewise linear DC line costs, `Qg` costs, and
a generator bus connected only by a DC line. Values and tolerances are
MATPOWER's. Also checks `add_userfcn`/`remove_userfcn` registration and
errors, `toggle_dcline` `'status'` and errors, the PYPOWER 5.1.16
signatures, `A`/`N` expansion in `ext2int`, and the `printpf` and
`savecase` callbacks.

	pytest pypower8/_test/test_dcline.py

test_speed_guards.py
--------------------

Checks on the speed changes of issue #7: the KKT matrix that `pips` fills
on a fixed pattern equals the one assembled from sparse products (random
matrices), a changed `Lxx` pattern is detected, the MIPS KKT solve uses
`spsolve` by default, `opf_model.linear_constraints` places each block on
its variables, and `makeB` gives the matrices of `makeYbus` on the modified
cases PYPOWER 5.1 built (`case14`, `case30`, `case118`).

	pytest pypower8/_test/test_speed_guards.py
