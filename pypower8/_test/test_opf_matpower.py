"""MATPOWER 8.1 OPF tests (port of parts of `t_opf_mips.m` and `t_opf_dc_mips.m`)

The reference solutions `data/soln9_*.mat` and the case files
`data/t_case9_opf*.m` are copied from MATPOWER 8.1 (`lib/t/`). The digits
passed to `assert_is` are those of the MATPOWER tests.

Not ported: the current balance and cartesian voltage formulations of the
AC OPF, user nonlinear constraints, and the PARDISO linear solver, which
pypower8 does not provide.
"""

import os

import numpy as np
import pytest
from scipy.io import loadmat
from scipy.sparse import csr_matrix

from pypower8.runopf import runopf
from pypower8.rundcopf import rundcopf
from pypower8.opf import opf
from pypower8.ppoption import ppoption
from pypower8.loadcase import loadcase
from pypower8.idx_bus import (BUS_AREA, BASE_KV, VMIN, VM, VA, LAM_P, LAM_Q,
                              MU_VMAX, MU_VMIN)
from pypower8.idx_gen import (GEN_BUS, PG, QG, QMAX, QMIN, VG, MBASE, APF,
                              PMAX, PMIN, MU_PMAX, MU_QMIN, PC1, QC2MAX)
from pypower8.idx_brch import ANGMAX, PF, QT, MU_SF, MU_ST
from pypower8.idx_cost import NCOST, COST

DATA = os.path.join(os.path.dirname(__file__), "data")
CASE = os.path.join(DATA, "t_case9_opf.m")

# column groups of t_opf_mips.m (0-based)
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

def soln(name, suffix=""):
    """bus, gen, branch, f reference solution from a MATPOWER .mat file"""
    d = loadmat(os.path.join(DATA, name + ".mat"))
    return (d["bus_soln" + suffix], d["gen_soln" + suffix],
            d["branch_soln" + suffix], float(d["f_soln" + suffix].squeeze()))

def opts(**kwargs):
    """MATPOWER test options for the MIPS AC OPF"""
    return ppoption(OUT_ALL=0, VERBOSE=0, OPF_VIOLATION=1e-6,
                    PDIPM_GRADTOL=1e-8, PDIPM_COMPTOL=1e-8,
                    PDIPM_COSTTOL=1e-9, **kwargs)

def assert_is(got, expected, digits):
    """MATPOWER `t_is`: max abs difference below 10^-digits"""
    got = np.asarray(got, dtype=float)
    expected = np.asarray(expected, dtype=float)
    assert got.shape == expected.shape
    assert np.max(np.abs(got - expected), initial=0) < 10**-digits

def check(r, reference, branch_mu=True):
    """All t_opf_mips.m comparisons of one result against a reference"""
    bus_soln, gen_soln, branch_soln, f_soln = reference
    bus, gen, branch = r["bus"], r["gen"], r["branch"]
    assert r["success"]
    assert_is(r["f"], f_soln, 3)
    assert_is(bus[:, IB_DATA], bus_soln[:, IB_DATA], 10)
    assert_is(bus[:, IB_VOLTAGE], bus_soln[:, IB_VOLTAGE], 3)
    assert_is(bus[:, IB_LAM], bus_soln[:, IB_LAM], 3)
    assert_is(bus[:, IB_MU], bus_soln[:, IB_MU], 2)
    assert_is(gen[:, IG_DATA], gen_soln[:, IG_DATA], 10)
    assert_is(gen[:, IG_DISP], gen_soln[:, IG_DISP], 3)
    assert_is(gen[:, IG_MU], gen_soln[:, IG_MU], 3)
    assert_is(branch[:, IBR_DATA], branch_soln[:, IBR_DATA], 10)
    assert_is(branch[:, IBR_FLOW], branch_soln[:, IBR_FLOW], 3)
    if branch_mu:
        assert_is(branch[:, IBR_MU], branch_soln[:, IBR_MU], 2)

@pytest.mark.parametrize("step_control", [0, 1])
def test_opf(step_control):
    """AC OPF of t_case9_opf matches soln9_opf, with and without step control"""
    check(runopf(CASE, opts(MIPS_STEP_CONTROL=step_control)), soln("soln9_opf"))

def test_opf_single_block_pwl():
    """A two-point piecewise linear cost on gen 2"""
    ppc = loadcase(CASE)
    ppc["gencost"][1, NCOST] = 2
    check(runopf(ppc, opts()), soln("soln9_opf"))

@pytest.mark.parametrize("lim", [1, "P"])
def test_opf_p_line_limit(lim):
    """Real power flow limits (soln9_opf_Plim, `opf.flow_lim = 'P'`)"""
    check(runopf(CASE, opts(OPF_FLOW_LIM=lim)), soln("soln9_opf_Plim"))

@pytest.mark.parametrize("lim", [3, "2"])
def test_opf_p2_line_limit(lim):
    """Squared real power flow limits (soln9_opf_Plim, `opf.flow_lim = '2'`)"""
    check(runopf(CASE, opts(OPF_FLOW_LIM=lim)), soln("soln9_opf_Plim"))

def test_opf_generalized_cost():
    """Quadratic costs given as the generalized N, fparm, H, Cw cost"""
    ppc = loadcase(CASE)
    ppc["gencost"] = np.array([
        [2, 1500, 0, 3, 0.11, 5, 0],
        [2, 2000, 0, 3, 0.085, 1.2, 0],
        [2, 3000, 0, 3, 0.1225, 1, 0],
    ], dtype=float)
    ref = runopf(ppc, opts())
    assert ref["success"]
    nb, ng = ppc["bus"].shape[0], ppc["gen"].shape[0]
    nxyz = 2 * nb + 2 * ng
    pg = np.arange(2 * nb, 2 * nb + ng)
    N = csr_matrix((ppc["baseMVA"] * np.ones(ng), (np.arange(ng), pg)), (ng, nxyz))
    fparm = np.array([[1, 0, 0, 1], [1, -100, 100, 1], [1, -10, 10, 1]], dtype=float)
    H = csr_matrix(2 * np.diag(ppc["gencost"][:, 4]))
    Cw = ppc["gencost"][:, 5].copy()
    ppc["gencost"][:, 4:7] = 0
    r = opf(ppc, csr_matrix((0, nxyz)), np.array([]), np.array([]), opts(),
            N, fparm, H, Cw)
    check(r, (ref["bus"], ref["gen"], ref["branch"][:, :MU_ST + 1], ref["f"]))

def test_opf_legacy_cost_deadzone():
    """Legacy user cost on Vm, solution inside the dead zone"""
    ppc = loadcase(CASE)
    nb, ng = ppc["bus"].shape[0], ppc["gen"].shape[0]
    nxyz = 2 * nb + 2 * ng
    ppc["N"] = csr_matrix((np.ones(nb), (np.arange(nb), np.arange(nb, 2 * nb))),
                          (nb, nxyz))
    ppc["fparm"] = np.ones((nb, 1)) * np.array([[2, 1.08, 0.02, 1e8]])
    ppc["Cw"] = np.ones(nb)
    check(runopf(ppc, opts()), soln("soln9_opf"))

    ppc["fparm"] = np.ones((nb, 1)) * np.array([[2, 1.08, 0.01, 1e8]])
    r = runopf(ppc, opts())
    assert r["success"]
    assert_is(r["f"], 9009.0890, 3)
    vm = r["bus"][:, VM]
    assert_is([vm.min(), vm.mean(), vm.max()], [1.066624, 1.083980, 1.091698], 5)

def test_opf_angle_limits():
    """Branch angle difference limits (soln9_opf_ang)"""
    ppc = loadcase(os.path.join(DATA, "t_case9_opfv2.m"))
    ppc["gen"][1:3, PC1:QC2MAX + 1] = 0
    check(runopf(ppc, opts()), soln("soln9_opf_ang"))

def _use_vg_case():
    ppc = loadcase(CASE)
    ppc["gen"] = ppc["gen"][[0, 1, 0, 2], :]
    ppc["gencost"] = ppc["gencost"][[0, 1, 0, 2], :]
    ppc["gen"][np.ix_([0, 2], [PMAX, PMIN])] /= 2
    ppc["gen"][2, [QMIN, QMAX]] = 0
    ppc["gencost"][np.ix_([0, 2], range(COST, ppc["gencost"].shape[1]))] /= 2
    ppc["gen"][0, VG] = 1.05
    ppc["gen"][2, VG] = 1.06
    return ppc

def test_opf_use_vg():
    """OPF_USE_VG = 1 and 0.9 (soln9_opf_vg)"""
    ppc = _use_vg_case()
    check(runopf(ppc, opts(OPF_USE_VG=1)), soln("soln9_opf_vg"))
    check(runopf(ppc, opts(OPF_USE_VG=0.9)), soln("soln9_opf_vg", "1"))

def test_opf_high_degree_pg_cost():
    """Polynomial Pg costs of degree 5 and 4"""
    ppc = loadcase(CASE)
    ppc["gencost"] = np.array([
        [2, 1500, 0, 6, 1e-6 / 5, 0, 0, 0, 0, 0],
        [2, 3000, 0, 5, 1e-4 / 4, 0, 0, 0, 0, 0],
        [2, 2000, 0, 3, 1 / 2, 0, 0, 0, 0, 0],
    ])
    r = runopf(ppc, opts())
    assert r["success"]
    assert_is(r["f"], 11899.4652, 4)
    assert_is(r["gen"][:, PG], [100.703628, 88.719864, 128.679485], 5)
    assert_is(r["gen"][:, QG], [8.151114, -27.105856, 12.471647], 5)
    vm = r["bus"][:, VM]
    assert_is([vm.min(), vm.mean(), vm.max()], [1.059191, 1.079404, 1.1], 5)

def test_opf_high_degree_qg_cost():
    """Polynomial Qg costs of degree 5 and 4"""
    ppc = loadcase(CASE)
    ppc["gencost"] = np.array([
        [2, 1500, 0, 6, 1e-6 / 5, 0, 0, 0, 0, 0],
        [2, 3000, 0, 5, 1e-4 / 4, 0, 0, 0, 0, 0],
        [2, 2000, 0, 3, 1 / 2, 0, 0, 0, 0, 0],
        [2, 0, 0, 6, 1e-6 / 5, 0, 0, 0, 0, 0],
        [2, 0, 0, 3, 1 / 2, 0, 0, 0, 0, 0],
        [2, 0, 0, 5, 1e-4 / 4, 0, 0, 0, 0, 0],
    ])
    r = runopf(ppc, opts())
    assert r["success"]
    assert_is(r["f"], 11998.8345, 4)
    assert_is(r["gen"][:, PG], [100.853092, 89.258007, 128.518423], 5)
    assert_is(r["gen"][:, QG], [-20.834352, -7.966093, 34.591995], 5)
    vm = r["bus"][:, VM]
    assert_is([vm.min(), vm.mean(), vm.max()], [1.007729, 1.050776, 1.1], 5)

def test_dcopf():
    """DC OPF of t_case9_opf matches soln9_dcopf"""
    bus_soln, gen_soln, branch_soln, f_soln = soln("soln9_dcopf")
    r = rundcopf(CASE, ppoption(OUT_ALL=0, VERBOSE=0, PDIPM_COMPTOL=1e-9))
    assert r["success"]
    assert_is(r["f"], f_soln, 3)
    assert_is(r["bus"][:, IB_DATA], bus_soln[:, IB_DATA], 10)
    assert_is(r["bus"][:, IB_VOLTAGE], bus_soln[:, IB_VOLTAGE], 3)
    assert_is(r["bus"][:, IB_LAM], bus_soln[:, IB_LAM], 3)
    assert_is(r["bus"][:, IB_MU], bus_soln[:, IB_MU], 2)
    assert_is(r["gen"][:, IG_DATA], gen_soln[:, IG_DATA], 10)
    assert_is(r["gen"][:, [PG]], gen_soln[:, [PG]], 3)
    assert_is(r["gen"][:, IG_MU], gen_soln[:, IG_MU], 3)
    assert_is(r["branch"][:, IBR_DATA], branch_soln[:, IBR_DATA], 10)
    assert_is(r["branch"][:, [PF, 15]], branch_soln[:, [PF, 15]], 3)
    assert_is(r["branch"][:, IBR_MU], branch_soln[:, IBR_MU], 2)
