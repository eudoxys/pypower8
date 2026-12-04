# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Builds the bus admittance matrix and branch admittance matrices.
"""

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix

from pypower8.idx_bus import BUS_I, GS, BS
from pypower8.idx_brch import F_BUS, T_BUS, BR_R, BR_X, BR_B, BR_STATUS, SHIFT, TAP


def makeYbus(baseMVA, bus, branch):
    """Builds the bus admittance matrix and branch admittance matrices.

    Returns the full bus admittance matrix (i.e. for all buses) and the
    matrices C{Yf} and C{Yt} which, when multiplied by a complex voltage
    vector, yield the vector currents injected into each line from the
    "from" and "to" buses respectively of each line. Does appropriate
    conversions to p.u.

    Differences from PYPOWER 5.1.16: buses that are not numbered
    consecutively raise C{ValueError} (as in MATPOWER 8.1) instead of
    printing a message and returning a wrong matrix; C{Ybus} always stores
    every diagonal element (zero for an isolated bus without shunt), which
    the Newton solver relies on; all three matrices are CSR with sorted
    indices.

    @see: L{makeSbus}

    @author: Ray Zimmerman (PSERC Cornell)
    """
    nb = bus.shape[0]          ## number of buses
    nl = branch.shape[0]       ## number of lines

    if np.any(bus[:, BUS_I] != np.arange(nb)):
        raise ValueError('makeYbus: buses must be numbered consecutively in '
                         'bus matrix; use ext2int() to convert to internal ordering')

    Yff, Yft, Ytf, Ytt = _branch_admittances(branch)
    Ysh = (bus[:, GS] + 1j * bus[:, BS]) / baseMVA

    f = branch[:, F_BUS].astype(np.intp)     ## list of "from" buses
    t = branch[:, T_BUS].astype(np.intp)     ## list of "to" buses
    il = np.arange(nl)

    i = np.r_[il, il]                        ## double set of row indices
    Yf = csr_matrix((np.r_[Yff, Yft], (i, np.r_[f, t])), (nl, nb))
    Yt = csr_matrix((np.r_[Ytf, Ytt], (i, np.r_[f, t])), (nl, nb))
    Yf.sum_duplicates()
    Yt.sum_duplicates()

    return _bus_matrix(f, t, Yff, Yft, Ytf, Ytt, Ysh), Yf, Yt


def _branch_admittances(branch, r=None, b=None, tap=None, shift=None):
    """@private Two-port admittances Yff, Yft, Ytf, Ytt of each branch

    `r`, `b`, `tap` (magnitude, 0 meaning 1) and `shift` (degrees) replace
    the branch columns when given (`makeB` zeroes some of them).
    """
    nl = branch.shape[0]
    r = branch[:, BR_R] if r is None else r
    b = branch[:, BR_B] if b is None else b
    tap = branch[:, TAP] if tap is None else tap
    shift = branch[:, SHIFT] if shift is None else shift

    stat = branch[:, BR_STATUS]              ## ones at in-service branches
    Ys = stat / (r + 1j * branch[:, BR_X])   ## series admittance
    Bc = stat * b                            ## line charging susceptance
    tap = np.where(tap != 0, tap, 1.0) * np.ones(nl)  ## default tap ratio = 1
    tap = tap * np.exp(1j * np.pi / 180 * shift) ## add phase shifters

    Ytt = Ys + 1j * Bc / 2
    Yff = Ytt / (tap * np.conj(tap))
    Yft = - Ys / np.conj(tap)
    Ytf = - Ys / tap
    return Yff, Yft, Ytf, Ytt


def _bus_matrix(f, t, Yff, Yft, Ytf, Ytt, Ysh):
    """@private Bus admittance matrix (CSR, canonical) from branch
    admittances and bus shunts; the shunt entries put every diagonal element
    in the sparsity pattern"""
    nb = len(Ysh)
    ib = np.arange(nb)
    Ybus = coo_matrix((np.r_[Yff, Yft, Ytf, Ytt, Ysh],
                       (np.r_[f, f, t, t, ib], np.r_[f, t, f, t, ib])),
                      (nb, nb)).tocsr()
    Ybus.sum_duplicates()
    return Ybus
