"""Checks on the speed-related internals of pips, opf_model, and makeB

These guard the changes of issue #7: the KKT matrix that `pips` fills on a
fixed pattern equals the one assembled from sparse products, the MIPS
linear solver default stays `spsolve` (the power flow's SuperLU setting
is 16 times slower on the case2383wp KKT matrices), `opf_model` builds its
linear constraint matrix without changing it, and `makeB` gives the
matrices of `makeYbus` on the modified cases it used to build.
"""

import os

import numpy as np
import pytest
from scipy.sparse import random as sprandom, csr_matrix, csc_matrix

import pypower8.pips as pips_module
from pypower8.pips import _KKTPattern, _Columns, _kkt
from pypower8.ppoption import ppoption
from pypower8.runopf import runopf
from pypower8.loadcase import loadcase
from pypower8.ext2int import ext2int
from pypower8.makeYbus import makeYbus
from pypower8.makeB import makeB
from pypower8.opf_model import opf_model
from pypower8.idx_bus import BS
from pypower8.idx_brch import BR_B, BR_R, TAP, SHIFT

DATA = os.path.join(os.path.dirname(__file__), "data")
CASES = os.path.join(os.path.dirname(__file__), "..", "_validate", "data", "cases")


def _random(m, n, density, rng, fmt):
    return sprandom(m, n, density=density, format=fmt, random_state=rng)


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_kkt_pattern_matches_sparse_products(seed):
    """`_KKTPattern.fill` equals [[Lxx + dh W dh', dg], [dg', 0]]"""
    rng = np.random.default_rng(seed)
    nx, nhn, nlin, ngn, ne = 30, 12, 20, 10, 4
    Lxx = _random(nx, nx, 0.1, rng, "csc")
    Lxx = (Lxx + Lxx.T).tocsc()
    dhn = _random(nx, nhn, 0.15, rng, "csc")
    Ai = _random(nlin, nx, 0.1, rng, "csr")
    dgn = _random(nx, ngn, 0.15, rng, "csc")
    Ae = _random(ne, nx, 0.2, rng, "csr")
    w = rng.uniform(0.1, 2.0, nhn + nlin)

    K = _KKTPattern(Lxx, dhn, Ai, dgn, Ae).fill(Lxx, dhn, w[:nhn], w[nhn:], dgn)
    dh = _Columns(dhn, Ai.T.tocsr(), Ai)
    dg = _Columns(dgn, Ae.T.tocsr(), Ae)
    expected = _kkt(Lxx + dh.gram(w), dg.tocsr())
    assert K.shape == expected.shape
    assert np.allclose(K.toarray(), expected.toarray(), rtol=1e-14, atol=1e-14)


def test_kkt_pattern_detects_pattern_change():
    """A new Lxx pattern is detected, so pips rebuilds the pattern"""
    rng = np.random.default_rng(3)
    nx = 10
    Lxx = csc_matrix(np.eye(nx))
    dhn = _random(nx, 3, 0.3, rng, "csc")
    dgn = _random(nx, 2, 0.3, rng, "csc")
    pattern = _KKTPattern(Lxx, dhn, csr_matrix((0, nx)), dgn, csr_matrix((0, nx)))
    assert pattern.matches(Lxx, dhn, dgn)
    Lxx2 = csc_matrix(np.eye(nx) + np.eye(nx, k=1))
    assert not pattern.matches(Lxx2, dhn, dgn)


def test_mips_default_linear_solver_is_spsolve(monkeypatch):
    """The MIPS KKT solve uses spsolve unless MIPS_LINSOLVER is set"""
    used = []
    original = pips_module.linsolve

    def record(A, b, solver=""):
        used.append(solver)
        return original(A, b, solver)

    monkeypatch.setattr(pips_module, "linsolve", record)
    ppc = loadcase(os.path.join(DATA, "t_case9_opf.m"))
    results = runopf(ppc, ppoption(VERBOSE=0, OUT_ALL=0))
    assert results["success"]
    assert used and set(used) == {"SPSOLVE"}


def test_linear_constraints_assembly():
    """A of opf_model.linear_constraints places each block on its variables"""
    om = opf_model({})
    om.add_vars("a", 2)
    om.add_vars("b", 3)
    om.add_vars("c", 2)
    om.add_constraints("lin1", csr_matrix([[1.0, 2.0, 3.0, 4.0]]), np.array([0.0]), np.array([1.0]), ["a", "c"])
    om.add_constraints("lin2", csr_matrix([[5.0, 0.0, 6.0], [0.0, 7.0, 0.0]]),
                      np.array([-1.0, -2.0]), np.array([2.0, 3.0]), ["b"])
    A, l, u = om.linear_constraints()
    expected = np.array([[1, 2, 0, 0, 0, 3, 4],
                         [0, 0, 5, 0, 6, 0, 0],
                         [0, 0, 0, 7, 0, 0, 0]], dtype=float)
    assert A.format == "csr"
    assert np.array_equal(A.toarray(), expected)
    assert np.array_equal(l, [0.0, -1.0, -2.0])
    assert np.array_equal(u, [1.0, 2.0, 3.0])


@pytest.mark.parametrize("case", ["case14", "case30", "case118"])
def test_makeB_equals_makeYbus_on_modified_cases(case):
    """makeB gives the B matrices of PYPOWER 5.1 (makeYbus of modified cases)"""
    ppc = ext2int(loadcase(os.path.join(CASES, case + ".m.gz")))
    baseMVA, bus, branch = ppc["baseMVA"], ppc["bus"], ppc["branch"]
    for alg in (2, 3):
        Bp, Bpp = makeB(baseMVA, bus, branch, alg)
        tb, br = bus.copy(), branch.copy()
        tb[:, BS] = 0
        br[:, BR_B] = 0
        br[:, TAP] = 1
        if alg == 2:
            br[:, BR_R] = 0
        Bp0 = -makeYbus(baseMVA, tb, br)[0].imag
        br = branch.copy()
        br[:, SHIFT] = 0
        if alg == 3:
            br[:, BR_R] = 0
        Bpp0 = -makeYbus(baseMVA, bus, br)[0].imag
        assert np.array_equal(Bp.toarray(), Bp0.toarray())
        assert np.array_equal(Bpp.toarray(), Bpp0.toarray())
