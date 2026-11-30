# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Solves the power flow using a full Newton's method (current balance, cartesian voltage).
"""

from pypower8 import _newton


def newtonpf_I_cart(Ybus, Sbus, V0, ref, pv, pq, ppopt=None):
    """Solves the power flow using a full Newton's method (current balance, cartesian voltage).

    Arguments and return values are those of L{newtonpf}. Port of MATPOWER
    8.1 C{newtonpf_I_cart}, selected in L{runpf} by C{PF_ALG} or by the
    C{PF_CURRENT_BALANCE} and C{PF_V_CARTESIAN} options.

    @see: L{runpf}, L{newtonpf}
    """
    return _newton.solve(_newton.I_cart, Ybus, Sbus, V0, ref, pv, pq, ppopt)
