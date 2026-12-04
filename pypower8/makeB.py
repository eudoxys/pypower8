# Copyright (c) 1996-2015 PSERC. All rights reserved.
# Use of this source code is governed by a BSD-style
# license that can be found in the LICENSE file.
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Builds the FDPF matrices, B prime and B double prime.
"""

from numpy import ones, zeros, intp, arange

from pypower8.idx_bus import BUS_I, GS, BS
from pypower8.idx_brch import F_BUS, T_BUS

from pypower8.makeYbus import _branch_admittances, _bus_matrix


def makeB(baseMVA, bus, branch, alg):
    """Builds the FDPF matrices, B prime and B double prime.

    Returns the two matrices B prime and B double prime used in the fast
    decoupled power flow. Does appropriate conversions to p.u. C{alg} is the
    value of the C{PF_ALG} option specifying the power flow algorithm.

    @see: L{fdpf}

    @author: Ray Zimmerman (PSERC Cornell)
    """
    ## algorithm: 2 or 'FDXB', 3 or 'FDBX' (MATPOWER 8.1 accepts both)
    if isinstance(alg, str):
        alg = {'FDXB': 2, 'FDBX': 3}.get(alg.upper())
    if alg not in (2, 3):
        raise ValueError("makeB: '%s' is not a valid value for ALG" % alg)

    ## constants
    ## pypower8: B' and B'' are built from the branch admittances directly
    ## instead of from two modified copies of the case passed to makeYbus
    ## (same matrices, without the copies and the branch matrices Yf, Yt)
    nb = bus.shape[0]          ## number of buses
    nl = branch.shape[0]       ## number of lines
    if (bus[:, BUS_I] != arange(nb)).any():
        raise ValueError('makeYbus: buses must be numbered consecutively in '
                         'bus matrix; use ext2int() to convert to internal ordering')
    f = branch[:, F_BUS].astype(intp)
    t = branch[:, T_BUS].astype(intp)
    zl = zeros(nl)

    ## B': no bus shunts, no line charging, no taps (phase shifters kept),
    ## and no line resistance in the XB method
    Ysh = bus[:, GS] / baseMVA + 0j
    Bp = -1 * _bus_matrix(f, t, *_branch_admittances(
        branch, r=zl if alg == 2 else None, b=zl, tap=ones(nl)), Ysh).imag

    ## B'': no phase shifters, and no line resistance in the BX method
    Ysh = (bus[:, GS] + 1j * bus[:, BS]) / baseMVA
    Bpp = -1 * _bus_matrix(f, t, *_branch_admittances(
        branch, r=zl if alg == 3 else None, shift=zl), Ysh).imag

    return Bp, Bpp
