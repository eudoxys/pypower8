"""DC line extension tests (port of MATPOWER 8.1 `t_dcline.m`)

`data/t_case9_dcline.m` and `data/case9.m` are copied from MATPOWER 8.1
(`lib/t/` and `data/`). The
expected values and the digits passed to `assert_is` are those of
`t_dcline.m`. The remaining tests check the userfcn registration
(`add_userfcn`, `remove_userfcn`), the PYPOWER 5.1.16 signatures of the DC
line modules, and the `printpf` and `savecase` callbacks.
"""

# pylint: disable=redefined-outer-name

import inspect
import io
import os
import warnings

import numpy as np
import pytest
from scipy.sparse import csr_matrix

from pypower8 import idx_dcline as c
from pypower8.add_userfcn import add_userfcn
from pypower8.remove_userfcn import remove_userfcn
from pypower8.run_userfcn import run_userfcn
from pypower8.toggle_dcline import (toggle_dcline, userfcn_dcline_ext2int,
                                    userfcn_dcline_formulation,
                                    userfcn_dcline_int2ext,
                                    userfcn_dcline_printpf,
                                    userfcn_dcline_savecase)
from pypower8.loadcase import loadcase
from pypower8.ppoption import ppoption
from pypower8.printpf import printpf
from pypower8.runopf import runopf
from pypower8.runpf import runpf
from pypower8.rundcopf import rundcopf
from pypower8.rundcpf import rundcpf
from pypower8.savecase import savecase
from pypower8.ext2int import ext2int
from pypower8.idx_bus import (BUS_I, BUS_AREA, BASE_KV, VMIN, VM, VA, LAM_P,
                              LAM_Q, MU_VMAX, MU_VMIN, BUS_TYPE, PV, PD, QD,
                              REF)
from pypower8.idx_gen import (GEN_BUS, PG, QG, QMAX, QMIN, VG, MBASE, APF,
                              PMIN, MU_PMAX, MU_QMIN)
from pypower8.idx_brch import ANGMAX, PF, QT, MU_SF, MU_ST, RATE_A, BR_STATUS
from pypower8.idx_cost import MODEL, NCOST, COST

DATA = os.path.join(os.path.dirname(__file__), "data")
CASE = os.path.join(DATA, "t_case9_dcline.m")
CASE9 = os.path.join(DATA, "case9.m")  # MATPOWER 8.1 case9 (pypower8.case9 is PYPOWER's)

# column groups of t_dcline.m (0-based)
IB_DATA = list(range(BUS_AREA + 1)) + list(range(BASE_KV, VMIN + 1))
IB_VOLTAGE = [VM, VA]
IB_LAM = [LAM_P, LAM_Q]
IB_MU = [MU_VMAX, MU_VMIN]
IG_DATA = [GEN_BUS, QMAX, QMIN] + list(range(MBASE, APF + 1))
IG_DISP = [PG, QG, VG]
IG_MU = list(range(MU_PMAX, MU_QMIN + 1))
IBR_DATA = list(range(ANGMAX + 1))
IBR_FLOW = list(range(PF, QT + 1))
IBR_MU = [MU_SF, MU_ST]
PQV = slice(c.PF, c.VT + 1)
MU = slice(c.MU_PMIN, c.MU_QMAXT + 1)

OPT = ppoption(OUT_ALL=0, VERBOSE=0, OPF_VIOLATION=1e-6, PDIPM_GRADTOL=1e-8,
               PDIPM_COMPTOL=1e-8, PDIPM_COSTTOL=1e-9)

def assert_is(got, expected, digits):
    """MATPOWER `t_is`: max abs difference below 10^-digits"""
    got = np.asarray(got, dtype=float)
    expected = np.asarray(expected, dtype=float)
    assert got.shape == expected.shape or expected.size == 1
    assert np.max(np.abs(got - expected), initial=0) < 10 ** -digits

def case0():
    """t_case9_dcline without dclinecost"""
    ppc = loadcase(CASE)
    del ppc["dclinecost"]
    return ppc

def solved_case(r):
    """case dict from a solution, as t_dcline.m builds mpc1"""
    return {"version": "2", "baseMVA": r["baseMVA"],
            "bus": r["bus"][:, :VMIN + 1].copy(),
            "gen": r["gen"][:, :APF + 1].copy(),
            "branch": r["branch"][:, :ANGMAX + 1].copy(),
            "gencost": r["gencost"].copy(),
            "dcline": r["dcline"][:, :c.LOSS1 + 1].copy()}

def add_injections(ppc1, r, ac=True):
    """replace the DC lines with equivalent bus injections"""
    for k in range(ppc1["dcline"].shape[0]):
        if ppc1["dcline"][k, c.BR_STATUS]:
            ff = np.flatnonzero(ppc1["bus"][:, BUS_I] == ppc1["dcline"][k, c.F_BUS])
            tt = np.flatnonzero(ppc1["bus"][:, BUS_I] == ppc1["dcline"][k, c.T_BUS])
            ppc1["bus"][ff, PD] += r["dcline"][k, c.PF]
            ppc1["bus"][tt, PD] -= r["dcline"][k, c.PT]
            if ac:
                ppc1["bus"][ff, QD] -= r["dcline"][k, c.QF]
                ppc1["bus"][tt, QD] -= r["dcline"][k, c.QT]
                ppc1["bus"][ff, VM] = r["dcline"][k, c.VF]
                ppc1["bus"][tt, VM] = r["dcline"][k, c.VT]
            ppc1["bus"][ff, BUS_TYPE] = PV
            ppc1["bus"][tt, BUS_TYPE] = PV
    return ppc1

def assert_same_pf(rp, r, gen=True):
    """t_dcline.m bus voltage, gen dispatch, and branch flow checks"""
    assert_is(rp["bus"][:, IB_VOLTAGE], r["bus"][:, IB_VOLTAGE], 3)
    if gen:
        assert_is(rp["gen"][:, IG_DISP], r["gen"][:, IG_DISP], 3)
    assert_is(rp["branch"][:, IBR_FLOW], r["branch"][:, IBR_FLOW], 3)

# --- AC OPF and PF, t_dcline.m --------------------------------------------

EXP_AC_PQV = [[10, 8.9, -10, 10, 1.0674, 1.0935],
              [2.2776, 2.2776, 0, 0, 1.0818, 1.0665],
              [0, 0, 0, 0, 1.0000, 1.0000],
              [10, 9.5, 0.0563, -10, 1.0778, 1.0665]]
EXP_AC_MU = [[0, 0.8490, 0.6165, 0, 0, 0.2938],
             [0, 0, 0, 0.4290, 0.0739, 0],
             [0, 0, 0, 0, 0, 0],
             [0, 7.2209, 0, 0, 0.0739, 0]]

@pytest.fixture(scope="module")
def ac_opf():
    """AC OPF with DC lines (no DC line cost)"""
    ppc = toggle_dcline(toggle_dcline(case0(), "on"), "off")
    ppc = toggle_dcline(ppc, "on")
    r = runopf(ppc, OPT)
    assert r["success"]
    return r

def test_ac_opf_no_dclines():
    """AC OPF with the callbacks toggled on then off matches the plain case"""
    ppc0 = case0()
    ppc = toggle_dcline(toggle_dcline(case0(), "on"), "off")
    r0 = runopf(ppc0, OPT)
    r = runopf(ppc, OPT)
    assert r0["success"] and r["success"]
    assert_is(r["f"], r0["f"], 8)
    assert_is(r["bus"][:, IB_DATA], r0["bus"][:, IB_DATA], 10)
    assert_is(r["bus"][:, IB_VOLTAGE], r0["bus"][:, IB_VOLTAGE], 3)
    assert_is(r["bus"][:, IB_LAM], r0["bus"][:, IB_LAM], 3)
    assert_is(r["bus"][:, IB_MU], r0["bus"][:, IB_MU], 2)
    assert_is(r["gen"][:, IG_DATA], r0["gen"][:, IG_DATA], 10)
    assert_is(r["gen"][:, IG_DISP], r0["gen"][:, IG_DISP], 3)
    assert_is(r["gen"][:, IG_MU], r0["gen"][:, IG_MU], 3)
    assert_is(r["branch"][:, IBR_DATA], r0["branch"][:, IBR_DATA], 10)
    assert_is(r["branch"][:, IBR_FLOW], r0["branch"][:, IBR_FLOW], 3)
    assert_is(r["branch"][:, IBR_MU], r0["branch"][:, IBR_MU], 2)

    # AC PF (no DC lines)
    ppc1 = solved_case(r)
    ppc1["bus"][:, VM] = 1
    ppc1["bus"][:, VA] = 0
    rp, success = runpf(ppc1, OPT)
    assert success
    assert_same_pf(rp, r)

def test_ac_opf_with_dclines(ac_opf):
    """AC OPF with DC lines"""
    assert_is(ac_opf["dcline"][:, PQV], EXP_AC_PQV, 4)
    assert_is(ac_opf["dcline"][:, MU], EXP_AC_MU, 3)

def test_ac_pf_with_dclines(ac_opf):
    """AC PF with DC lines reproduces the AC OPF solution"""
    r = ac_opf
    ppc1 = toggle_dcline(solved_case(r), "on")
    ppc1["bus"][:, VM] = 1
    ppc1["bus"][:, VA] = 0
    rp, success = runpf(ppc1, OPT)
    assert success
    assert_is(rp["bus"][:, IB_VOLTAGE], r["bus"][:, IB_VOLTAGE], 3)
    assert_is(rp["gen"][1, QG] + rp["dcline"][0, c.QF],
              r["gen"][1, QG] + r["dcline"][0, c.QF], 3)
    rp["gen"][1, QG] = r["gen"][1, QG]
    assert_same_pf(rp, r)

def test_ac_pf_equivalent_injections(ac_opf):
    """AC PF with the DC lines replaced by bus injections"""
    r = ac_opf
    ppc1 = solved_case(r)
    ppc1["bus"][:, VM] = 1
    ppc1["bus"][:, VA] = 0
    rp, success = runpf(add_injections(ppc1, r), OPT)
    assert success
    assert_same_pf(rp, r)

# --- DC OPF and PF, t_dcline.m --------------------------------------------

@pytest.fixture(scope="module")
def dc_opf():
    """DC OPF with DC lines"""
    ppc = case0()
    ppc["gen"][0, PMIN] = 10
    ppc["branch"][4, RATE_A] = 100
    r = rundcopf(toggle_dcline(ppc, "on"), OPT)
    assert r["success"]
    return r

def test_dc_opf_with_dclines(dc_opf):
    """DC OPF with DC lines"""
    assert_is(dc_opf["dcline"][:, PQV], [[10, 8.9, 0, 0, 1.01, 1],
                                         [2, 2, 0, 0, 1, 1],
                                         [0, 0, 0, 0, 1, 1],
                                         [10, 9.5, 0, 0, 1, 0.98]], 4)
    assert_is(dc_opf["dcline"][:, MU], [[0, 1.8602, 0, 0, 0, 0],
                                        [1.8507, 0, 0, 0, 0, 0],
                                        [0, 0, 0, 0, 0, 0],
                                        [0, 0.2681, 0, 0, 0, 0]], 3)

def test_dc_pf_with_dclines(dc_opf):
    """DC PF with DC lines reproduces the DC OPF solution"""
    ppc1 = toggle_dcline(solved_case(dc_opf), "on")
    ppc1["bus"][:, VA] = 0
    rp, success = rundcpf(ppc1, OPT)
    assert success
    assert_same_pf(rp, dc_opf)

def test_dc_pf_equivalent_injections(dc_opf):
    """DC PF with the DC lines replaced by bus injections"""
    ppc1 = solved_case(dc_opf)
    ppc1["bus"][:, VA] = 0
    rp, success = rundcpf(add_injections(ppc1, dc_opf, ac=False), OPT)
    assert success
    assert_same_pf(rp, dc_opf)

# --- DC line costs, t_dcline.m --------------------------------------------

EXP1 = [[10, 8.9, -10, 10, 1.0663, 1.0936],
        [7.8429, 7.8429, 0, 0, 1.0809, 1.0667],
        [0, 0, 0, 0, 1.0000, 1.0000],
        [6.0549, 5.7522, -0.5897, -10, 1.0778, 1.0667]]
EXP2 = [[0, 0.7605, 0.6226, 0, 0, 0.2980],
        [0, 0, 0, 0.4275, 0.0792, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0.0792, 0]]

def _cost_case(cost_row=None, qcost=False):
    ppc = toggle_dcline(loadcase(CASE), "on")
    if cost_row is not None:
        ppc["dclinecost"][3, :8] = cost_row
    if qcost:
        gc = np.r_[ppc["gencost"], ppc["gencost"]]
        gc[3:, COST:] = 0
        gc[3:, MODEL] = 2
        gc[3:, NCOST] = 2
        gc[4, COST + 1] = 1
        ppc["gencost"] = gc
    return ppc

@pytest.mark.parametrize("cost_row,qcost", [
    (None, False),
    ([2, 0, 0, 4, 0, 0, 7.3, 0], False),
    ([1, 0, 0, 2, 0, 0, 10, 73], False),
    ([1, 0, 0, 2, 0, 0, 10, 73], True),
], ids=["poly", "poly-cubic", "pwl", "pwl-qg-cost"])
def test_ac_opf_dcline_cost(cost_row, qcost):
    """AC OPF with polynomial and piecewise linear DC line costs"""
    r = runopf(_cost_case(cost_row, qcost), OPT)
    assert r["success"]
    assert_is(r["dcline"][:, PQV], EXP1, 4)
    assert_is(r["dcline"][:, MU], EXP2, 3)

# --- isolated generator bus connected by a DC line, t_dcline.m ------------

@pytest.fixture(scope="module")
def isolated():
    """case9 with bus 2 connected by a DC line instead of an AC line"""
    ppc = loadcase(CASE9)
    ppc["dcline"] = np.array([[8, 2, 1, -163, 163, 0, 0, 1.025, 1.025,
                               -200, 200, 0, 0, 0, 0, 0, 0]], dtype=float)
    ppc["branch"][6, BR_STATUS] = 0
    ppc["bus"][1, BUS_TYPE] = REF
    return toggle_dcline(ppc, "on")

def test_isolated_ac_opf(isolated):
    """AC OPF, isolated gen bus with DC connection"""
    r = runopf(isolated, OPT)
    assert r["success"]
    assert_is(r["dcline"][:, PQV], [[-134.3323, -134.3323, 0, 0, 1.1, 1]], 4)
    assert_is(r["dcline"][:, MU], [[0, 0, 0.1311, 0, 0, 0]], 4)

def test_isolated_ac_pf(isolated):
    """AC PF, isolated gen bus with DC connection"""
    r, success = runpf(isolated, OPT)
    assert success
    assert_is(r["dcline"][:, PQV], [[-163, -163, -9.6926, 0, 1.025, 1.025]], 4)

def test_isolated_dc_opf(isolated):
    """DC OPF, isolated gen bus with DC connection"""
    r = rundcopf(isolated, OPT)
    assert r["success"]
    assert_is(r["dcline"][:, PQV], [[-134.3776, -134.3776, 0, 0, 1.025, 1.025]], 4)
    assert_is(r["dcline"][:, MU], [[0, 0, 0, 0, 0, 0]], 3)

def test_isolated_dc_pf(isolated):
    """DC PF, isolated gen bus with DC connection"""
    r, success = rundcpf(isolated, OPT)
    assert success
    assert_is(r["dcline"][:, PQV], [[-163, -163, 0, 0, 1.025, 1.025]], 4)

# --- pypower8 checks -------------------------------------------------------

PYPOWER516 = {
    add_userfcn: ["ppc", "stage", "fcn", "args", "allow_multiple"],
    remove_userfcn: ["ppc", "stage", "fcn"],
    toggle_dcline: ["ppc", "on_off"],
    userfcn_dcline_ext2int: ["ppc", "args"],
    userfcn_dcline_formulation: ["om", "args"],
    userfcn_dcline_int2ext: ["results", "args"],
    userfcn_dcline_printpf: ["results", "fd", "ppopt", "args"],
    userfcn_dcline_savecase: ["ppc", "fd", "prefix", "args"],
}

@pytest.mark.parametrize("fcn", list(PYPOWER516), ids=lambda f: f.__name__)
def test_pypower516_signatures(fcn):
    """Parameters are those of PYPOWER 5.1.16"""
    assert list(inspect.signature(fcn).parameters) == PYPOWER516[fcn]

def test_idx_dcline():
    """Constants are module attributes and entries of the PYPOWER dict `c`"""
    assert c.c["F_BUS"] == c.F_BUS == 0
    assert c.c["LOSS1"] == c.LOSS1 == 16
    assert c.c["MU_QMAXT"] == c.MU_QMAXT == 22
    assert len(c.c) == 23
    assert all(getattr(c, name) == value for name, value in c.c.items())

def test_userfcn_registration():
    """add_userfcn and remove_userfcn follow MATPOWER 8.1"""
    def cb(ppc, args):
        ppc["called"] = args
        return ppc
    ppc = add_userfcn({}, "ext2int", cb, args=[1])
    assert ppc["userfcn"]["ext2int"] == [{"fcn": cb, "args": [1]}]
    assert run_userfcn(ppc["userfcn"], "ext2int", {})["called"] == [1]
    with pytest.raises(ValueError, match="already been added"):
        add_userfcn(ppc, "ext2int", cb)
    add_userfcn(ppc, "ext2int", cb, allow_multiple=True)
    assert len(ppc["userfcn"]["ext2int"]) == 2
    with pytest.raises(ValueError, match="valid callback stage"):
        add_userfcn(ppc, "nostage", cb)
    remove_userfcn(ppc, "ext2int", cb)
    remove_userfcn(ppc, "ext2int", cb)
    assert not ppc["userfcn"]["ext2int"]
    remove_userfcn(ppc, "int2ext", cb)  # not registered: no change
    remove_userfcn({}, "int2ext", cb)

def test_toggle_status_and_errors():
    """'status', bad arguments, bad data, and double toggles"""
    ppc = loadcase(CASE)
    assert toggle_dcline(ppc, "status") == 0
    toggle_dcline(ppc, "ON")
    assert toggle_dcline(ppc, "status") == 1
    with pytest.raises(ValueError, match="already been added"):
        toggle_dcline(ppc, "on")
    toggle_dcline(ppc, "off")
    assert toggle_dcline(ppc, "status") == 0
    assert all(not ppc["userfcn"][s] for s in ppc["userfcn"] if s != "status")
    with pytest.raises(ValueError, match="2nd argument"):
        toggle_dcline(ppc, "maybe")
    with pytest.raises(ValueError, match="'dcline' field"):
        toggle_dcline(loadcase(CASE9), "on")
    bad = loadcase(CASE)
    bad["dclinecost"] = bad["dclinecost"][:2]
    with pytest.raises(ValueError, match="do not match"):
        toggle_dcline(bad, "on")
    neg = case0()
    neg["dcline"][0, c.LOSS0] = -1
    with pytest.warns(UserWarning, match="loss can be negative"):
        toggle_dcline(neg, "on")

def test_input_not_modified():
    """Solving does not change the input DC line data or, for runpf, the case"""
    ppc = toggle_dcline(loadcase(CASE), "on")
    saved = {key: ppc[key].copy() for key in ("bus", "gen", "gencost", "dcline", "dclinecost")}
    runpf(ppc, OPT)
    for key, value in saved.items():
        assert np.array_equal(ppc[key], value), key
    runopf(ppc, OPT)  # runopf changes the input gen matrix, with or without DC lines
    for key in ("dcline", "dclinecost", "gencost"):
        assert np.array_equal(ppc[key], saved[key]), key

def test_results_shape():
    """Results keep every DC line, external bus numbers, and the original gens"""
    ppc = toggle_dcline(loadcase(CASE), "on")
    r = runopf(ppc, OPT)
    assert r["dcline"].shape == (4, c.MU_QMAXT + 1)
    assert np.array_equal(r["dcline"][:, :c.BR_STATUS + 1], ppc["dcline"][:, :c.BR_STATUS + 1])
    assert r["gen"].shape[0] == ppc["gen"].shape[0]
    assert r["gencost"].shape[0] == ppc["gencost"].shape[0]
    assert np.array_equal(r["dclinecost"], ppc["dclinecost"])
    rp, _ = runpf(ppc, OPT)
    assert rp["gen"].shape[0] == ppc["gen"].shape[0]
    assert not rp["dcline"][:, c.MU_PMIN:].any()  # no multipliers after PF

def test_ext2int_expands_a_and_n():
    """User constraint and cost matrices get columns for the dummy gens"""
    ppc = toggle_dcline(case0(), "on")
    nb, ng = ppc["bus"].shape[0], ppc["gen"].shape[0]
    ppc["A"] = csr_matrix(np.ones((1, 2 * nb + 2 * ng)))
    ppc["N"] = csr_matrix(np.ones((2, 2 * nb + 2 * ng + 1)))
    ppci = ext2int(ppc)
    assert ppci["A"].shape == (1, 2 * nb + 2 * ng + 4 * 3)
    assert ppci["N"].shape == (2, 2 * nb + 2 * ng + 1 + 4 * 3)
    # dummy gen columns (Pg after the original gens, Qg likewise) are empty
    pg = 2 * nb + ng + np.arange(6)
    qg = 2 * nb + 2 * ng + 6 + np.arange(6)
    assert ppci["A"][:, np.r_[pg, qg]].nnz == 0
    assert ppci["gen"].shape[0] == ng + 2 * 3

def test_printpf():
    """The DC line report follows the standard report"""
    r = runopf(toggle_dcline(loadcase(CASE), "on"), OPT)
    fd = io.StringIO()
    printpf(r, fd, ppoption(OUT_ALL=1))
    text = fd.getvalue()
    assert "DC Line Data" in text and "DC Line Constraints" in text
    assert "    2       7       9       7.84       7.84       0.00" in text
    rp, _ = runpf(toggle_dcline(loadcase(CASE), "on"), OPT)
    fd = io.StringIO()
    printpf(rp, fd, ppoption(OUT_ALL=1))
    assert "DC Line Data" in fd.getvalue()

def test_savecase(tmp_path):
    """A saved case with DC lines loads and solves to the same result"""
    ppc = toggle_dcline(loadcase(CASE), "on")
    fname = savecase(str(tmp_path / "t_case9_dcline_saved.py"), ppc)
    saved = loadcase(fname)
    assert np.array_equal(saved["dcline"], ppc["dcline"])
    assert np.array_equal(saved["dclinecost"], ppc["dclinecost"])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        r = runopf(toggle_dcline(saved, "on"), OPT)
    assert_is(r["dcline"][:, PQV], EXP1, 4)
