"""MATPOWER 8.1 power flow tests (port of `t_pf_ac.m` and `t_pf_dc.m`)

The reference solutions `data/soln9_*.mat` and the case files
`data/t_case9_*.m` are copied from MATPOWER 8.1 (`lib/t/`). The tolerances
are those of the MATPOWER tests (`t_is(..., 6)` is 1e-6).
"""

import os

import numpy as np
import pytest
from scipy.io import loadmat

from pypower8.runpf import runpf
from pypower8.rundcpf import rundcpf
from pypower8.ppoption import ppoption
from pypower8.loadcase import loadcase
from pypower8.case14 import case14
from pypower8.idx_bus import BUS_I, BUS_TYPE, VA, PQ, PV, REF, NONE
from pypower8.idx_gen import GEN_BUS, PG, QG, QMAX, QMIN, VG, PMIN, PMAX
from pypower8.idx_brch import F_BUS, T_BUS

DATA = os.path.join(os.path.dirname(__file__), "data")
CASE = os.path.join(DATA, "t_case9_pf.m")

ALGS = ["NR", "NR-SP", "NR-SC", "NR-SH", "NR-IP", "NR-IC", "NR-IH", "FDXB", "FDBX", "GS", "ZG"]

def soln(name):
    """bus, gen, branch reference solution from a MATPOWER .mat file"""
    d = loadmat(os.path.join(DATA, name + ".mat"))
    return d["bus_soln"], d["gen_soln"], d["branch_soln"]

def opts(alg, **kwargs):
    """MATPOWER test options for one algorithm"""
    return ppoption(OUT_ALL=0, PF_TOL=1e-9, VERBOSE=0, PF_ALG=alg, **kwargs)

def assert_is(got, expected, digits):
    """MATPOWER `t_is`: max abs difference below 10^-digits"""
    got = np.asarray(got, dtype=float)
    expected = np.asarray(expected, dtype=float)
    if expected.ndim == 2 and got.ndim == 2:
        got = got[:, :expected.shape[1]]
    assert got.shape == expected.shape
    assert np.max(np.abs(got - expected), initial=0) < 10**-digits

@pytest.mark.parametrize("alg", ALGS)
def test_ac_pf(alg):
    """AC power flow of t_case9_pf matches soln9_pf"""
    bus_soln, gen_soln, branch_soln = soln("soln9_pf")
    r, success = runpf(CASE, opts(alg))
    assert success
    assert_is(r["bus"], bus_soln, 6)
    assert_is(r["gen"], gen_soln, 6)
    assert_is(r["branch"], branch_soln, 6)

@pytest.mark.parametrize("alg", ALGS)
def test_ac_pf_vg(alg):
    """Generator voltage setpoints other than 1 p.u. (soln9_pf_vg)"""
    bus_soln, gen_soln, branch_soln = soln("soln9_pf_vg")
    ppc = loadcase(CASE)
    ppc["gen"][:, VG] = [1.04, 1.025, 1.025]
    r, success = runpf(ppc, opts(alg))
    assert success
    assert_is(r["bus"], bus_soln, 6)
    assert_is(r["gen"], gen_soln, 6)
    assert_is(r["branch"], branch_soln, 6)

QG_CASES = [
    # (gen 1 QMIN QMAX, gen 2 QMIN QMAX, expected QG of gens 1 and 2)
    ((10, 10), (0, 50), (10, 14.07)),
    ((10, 10), (-50, -50), (42.03, -17.97)),
    ((0, 50), (0, 100), (8.02, 16.05)),
    ((-50, 0), (50, 150), (-50 + 8.02, 50 + 16.05)),
    ((-50, np.inf), (50, 150), (-31.61, 55.68)),
    ((-50, np.inf), (50, np.inf), (-33.12, 57.18)),
    ((-50, np.inf), (-np.inf, 150), (76.07, -52)),
    ((-np.inf, np.inf), (-np.inf, np.inf), (12.03, 12.03)),
    ]

@pytest.mark.parametrize("alg", ALGS)
def test_ac_pf_qg_split(alg):
    """Reactive power of several generators at one bus (MATPOWER 8.1)"""
    ppc = loadcase(CASE)
    ppc["gen"][0, [QG, QMIN, QMAX]] = [10, 20, 20]
    r, success = runpf(ppc, opts(alg))
    assert success
    assert_is(r["gen"][0, QG], 24.07, 2)
    ppc["gen"] = np.r_[ppc["gen"][:1, :], ppc["gen"]]
    for g1, g2, expected in QG_CASES:
        ppc["gen"][0, [QMIN, QMAX]] = g1
        ppc["gen"][1, [QMIN, QMAX]] = g2
        r, success = runpf(ppc, opts(alg))
        assert success
        assert_is(r["gen"][:2, QG], expected, 2)

@pytest.mark.parametrize("alg", ALGS)
def test_ac_pf_q_allocation(alg):
    """Reactive generation allocation at PV and PQ buses"""
    ppc = loadcase(CASE)
    ppc["gen"] = np.array([
        [1, 0, 0, 300, -300, 1, 100, 1, 250, 10] + [0] * 11,
        [2, 54, 0, 0, -5, 1, 100, 1, 300, 10] + [0] * 11,
        [2, 54, 0, 5, -5, 1, 100, 1, 300, 10] + [0] * 11,
        [2, 55, 0, 25, 10, 1, 100, 1, 300, 10] + [0] * 11,
        [30, 25, 1, 300, -300, 1, 100, 1, 270, 10] + [0] * 11,
        [30, 30, 2, 300, -300, 1, 100, 1, 270, 10] + [0] * 11,
        [30, 30, -3, 300, -300, 1, 100, 1, 270, 10] + [0] * 11,
        ], dtype=float)
    ppc["bus"][2, BUS_TYPE] = PQ
    r, success = runpf(ppc, opts(alg))
    assert success
    assert_is(r["gen"][1:4, QG], np.array([-5, -5, 10]) + np.array([1, 2, 3]) * 1.989129794, 7)
    assert_is(r["gen"][4:7, QG], [1, 2, -3], 8)

def _islands():
    ppc0 = loadcase(CASE)
    ppc0["gen"][0, PG] = 60
    ppc0["gen"][0, QG] = 10
    ppc0["gen"][0, [PMIN, PMAX, QMIN, QMAX, PG, QG]] /= 2
    ppc0["gen"] = np.r_[ppc0["gen"][:1, :], ppc0["gen"]]
    nb = ppc0["bus"].shape[0]
    ppc1 = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in ppc0.items()}
    ppc1["bus"][:, BUS_I] += nb
    ppc1["branch"][:, [F_BUS, T_BUS]] += nb
    ppc1["gen"][:, GEN_BUS] += nb
    ppc = dict(ppc0)
    for key in ("bus", "branch", "gen"):
        ppc[key] = np.r_[ppc0[key], ppc1[key]]
    ppc.pop("gencost", None)
    return ppc

@pytest.mark.parametrize("alg", ALGS)
def test_ac_pf_islands(alg):
    """Network with two islands, each with a reference bus"""
    bus_soln, gen_soln, _ = soln("soln9_pf")
    ppc = _islands()
    r, success = runpf(ppc, opts(alg))
    assert success
    assert_is(r["bus"][:9, VA], bus_soln[:, VA], 7)
    assert_is(r["bus"][9:18, VA], bus_soln[:, VA], 7)
    Pg = np.r_[gen_soln[0, PG] - 30, 30, gen_soln[1:3, PG]]
    assert_is(r["gen"][:4, PG], Pg, 6)
    assert_is(r["gen"][4:8, PG], Pg, 6)

@pytest.mark.parametrize("alg", ALGS)
def test_ac_pf_all_isolated(alg):
    """All buses isolated: success is 0, no exception"""
    ppc = _islands()
    ppc["bus"][:, BUS_TYPE] = NONE
    r, success = runpf(ppc, opts(alg))
    assert success == 0

def _case14_qlim():
    ppc = case14()
    ppc["gen"][0, QMIN] = -10
    ppc["gen"][:, QMAX] = [10, 30, 29, 15, 15]
    return ppc

@pytest.mark.parametrize("alg", ALGS)
def test_ac_pf_q_limits(alg):
    """ENFORCE_Q_LIMS 0, 1, and 2 on case14 (MATPOWER 8.1 results)"""
    ppc = _case14_qlim()
    bt0 = ppc["bus"][:, BUS_TYPE].copy()
    r, success = runpf(ppc, opts(alg, ENFORCE_Q_LIMS=0))
    assert success
    assert_is(r["bus"][:, BUS_TYPE], bt0, 12)
    assert_is(r["gen"][:, QG], [-16.549300542, 43.557100134, 25.075348495,
                                12.730944405, 17.623451366], 6)

    r, success = runpf(ppc, opts(alg, ENFORCE_Q_LIMS=1))
    bt = bt0.copy()
    bt[[0, 1, 2, 7]] = [PQ, PQ, REF, PQ]
    assert success == 0
    assert_is(r["bus"][:, BUS_TYPE], bt, 12)
    assert_is(r["gen"][:, QG], [-10, 30, 31.608422873, 16.420423190, 15], 4)

    r, success = runpf(ppc, opts(alg, ENFORCE_Q_LIMS=2))
    bt = bt0.copy()
    bt[[0, 1, 2, 5, 7]] = [REF, PQ, PQ, PQ, PQ]
    assert success
    assert_is(r["bus"][:, BUS_TYPE], bt, 12)
    assert_is(r["gen"][:, QG], [-6.30936644, 30, 29, 15, 15], 5)

@pytest.mark.parametrize("alg", ["NR-SP", "NR-IC"])
def test_ac_pf_q_limits_case14(alg):
    """ENFORCE_Q_LIMS on case14: iterations and reference angle"""
    r, success = runpf(case14(), opts("NR-SP", ENFORCE_Q_LIMS=1))
    assert success
    assert r["iterations"] == 5
    assert_is(r["bus"][0, VA], 0, 12)

def test_dc_pf():
    """DC power flow of t_case9_pf matches soln9_dcpf (t_pf_dc.m)"""
    bus_soln, gen_soln, branch_soln = soln("soln9_dcpf")
    r, success = rundcpf(CASE, ppoption(OUT_ALL=0, VERBOSE=0))
    assert success
    assert_is(r["bus"], bus_soln, 6)
    assert_is(r["gen"], gen_soln, 6)
    assert_is(r["branch"], branch_soln, 6)
