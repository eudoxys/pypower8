"""Branch flow limit types (`OPF_FLOW_LIM`, MATPOWER 8.1 `opf.flow_lim`)

`'P'` (1) limits the signed real power at each end of a branch, linearly;
`'2'` (3) limits its square, so it binds in both directions. The fast AC
OPF model (`_acopf.ACOPF`) and the PYPOWER functions `opf_consfcn` and
`opf_hessfcn` must agree with each other and with finite differences.
"""

import numpy as np
import pytest

from pypower8.case9 import case9
from pypower8.runopf import runopf
from pypower8.ppoption import ppoption
from pypower8.ext2int import ext2int
from pypower8.opf_setup import opf_setup
from pypower8.makeYbus import makeYbus
from pypower8.opf_consfcn import opf_consfcn
from pypower8.opf_hessfcn import opf_hessfcn
from pypower8._acopf import ACOPF
from pypower8._common import flow_lim
from pypower8.idx_bus import MU_VMIN
from pypower8.idx_gen import MU_QMIN
from pypower8.idx_brch import RATE_A, PF, PT, MU_SF, MU_ST, MU_ANGMAX

def _opt(lim):
    return ppoption(OPF_FLOW_LIM=lim, VERBOSE=0, OUT_ALL=0)

@pytest.mark.parametrize("lim", ["P", "p", 1])
def test_p_limit_is_signed(lim):
    """A lossless branch limited to 60 MW binds only at the end where +60 flows"""
    ppc = case9()
    ppc["branch"][0, RATE_A] = 60
    res = runopf(ppc, _opt(lim))
    assert res["success"]
    br = res["branch"][0]
    assert br[PF] == pytest.approx(60, abs=1e-4)
    assert br[PT] == pytest.approx(-60, abs=1e-4)
    assert br[MU_SF] == pytest.approx(10.1072, abs=1e-3)
    assert br[MU_ST] == pytest.approx(0, abs=1e-6)

@pytest.mark.parametrize("lim", ["2", 3])
def test_p_squared_limit_binds_both_ends(lim):
    """The squared limit binds at both ends of the same branch"""
    ppc = case9()
    ppc["branch"][0, RATE_A] = 60
    res = runopf(ppc, _opt(lim))
    assert res["success"]
    br = res["branch"][0]
    assert br[PF] == pytest.approx(60, abs=1e-4)
    assert br[MU_SF] == pytest.approx(5.0536, abs=1e-3)
    assert br[MU_ST] == pytest.approx(br[MU_SF], abs=1e-4)

def test_flow_lim_codes():
    """Letters and numbers map to the same codes; others are refused"""
    for value, code in (("S", 0), ("P", 1), ("I", 2), ("2", 3), (0, 0), (3, 3)):
        assert flow_lim({"OPF_FLOW_LIM": value}) == code
    for value in ("X", 4, -1):
        with pytest.raises(ValueError):
            flow_lim({"OPF_FLOW_LIM": value})

def _model(lim):
    ppc = case9()
    ppc["branch"][:, RATE_A] = [60, 0, 80, 90, 0, 100, 70, 0, 50]
    ppc["bus"] = np.c_[ppc["bus"], np.zeros((9, MU_VMIN + 1 - ppc["bus"].shape[1]))]
    ppc["gen"] = np.c_[ppc["gen"], np.zeros((3, MU_QMIN + 1 - ppc["gen"].shape[1]))]
    ppc["branch"] = np.c_[ppc["branch"], np.zeros((9, MU_ANGMAX + 1 - ppc["branch"].shape[1]))]
    ppc = ext2int(ppc)
    opt = _opt(lim)
    om = opf_setup(ppc, opt)
    om.build_cost_params()
    Ybus, Yf, Yt = makeYbus(ppc["baseMVA"], ppc["bus"], ppc["branch"])
    model = ACOPF(om, opt, Ybus, Yf, Yt)
    il = model.il
    rng = np.random.default_rng(1)
    x = np.zeros(om.getN("var"))
    x[model.iVa] = rng.uniform(-0.3, 0.3, len(model.iVa))
    x[model.iVm] = rng.uniform(0.95, 1.05, len(model.iVm))
    x[model.iPg] = rng.uniform(0.5, 1.5, len(model.iPg))
    x[model.iQg] = rng.uniform(-0.2, 0.2, len(model.iQg))
    return om, opt, Ybus, Yf[il, :], Yt[il, :], il, model, x

@pytest.mark.parametrize("lim", [0, 1, 2, 3])
def test_constraints_and_hessian(lim):
    """ACOPF, opf_consfcn and opf_hessfcn agree, and match finite differences"""
    om, opt, Ybus, Yf, Yt, il, model, x = _model(lim)
    h, g, dh, dg = model.constraints(x)
    h2, g2, dh2, dg2 = opf_consfcn(x, om, Ybus, Yf, Yt, opt, il)
    np.testing.assert_allclose(h, h2, atol=1e-12)
    np.testing.assert_allclose(dh.toarray(), dh2.toarray(), atol=1e-10)

    ## gradient by central differences
    eps = 1e-6
    num = np.zeros((len(x), len(h)))
    for k in range(len(x)):
        e = np.zeros(len(x))
        e[k] = eps
        num[k] = (model.constraints(x + e)[0] - model.constraints(x - e)[0]) / (2 * eps)
    np.testing.assert_allclose(dh.toarray(), num, atol=1e-6)

    ## Hessian of the flow limit terms by differences of their gradients
    rng = np.random.default_rng(2)
    lmbda = {"eqnonlin": np.zeros(len(g)), "ineqnonlin": rng.uniform(0.1, 1, len(h))}
    H = model.hessian(x, lmbda, cost_mult=0.0).toarray()
    H2 = opf_hessfcn(x, lmbda, om, Ybus, Yf, Yt, opt, il, 0.0).toarray()
    np.testing.assert_allclose(H, H2, atol=1e-8)
    mu = lmbda["ineqnonlin"]
    num = np.zeros((len(x), len(x)))
    for k in range(len(x)):
        e = np.zeros(len(x))
        e[k] = eps
        num[k] = (model.constraints(x + e)[2] @ mu - model.constraints(x - e)[2] @ mu) / (2 * eps)
    np.testing.assert_allclose(H, num, atol=1e-5)
