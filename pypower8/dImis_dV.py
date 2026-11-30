# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Computes partial derivatives of the current balance w.r.t. voltage.
"""

import numpy as np
from scipy.sparse import issparse, csr_matrix


def dImis_dV(Sbus, Ybus, V, vcart=False):
    """Computes partial derivatives of the current balance w.r.t. voltage.

    The current balance mismatch is C{Imis = Ybus * V - conj(Sbus / V)}.
    Returns the derivatives w.r.t. voltage angle and magnitude (polar,
    the default), or w.r.t. the real and imaginary parts of the voltage
    (C{vcart=True}), in that order::

        dImis/dVa = j * (Ybus * diag(V) - diag(Ibus))
        dImis/dVm = Ybus * diag(V / abs(V)) + diag(Ibus / abs(V))
        dImis/dVr = Ybus + diag(conj(Sbus / V^2))
        dImis/dVi = j * (Ybus - diag(conj(Sbus / V^2)))

    where C{Ibus = conj(Sbus / V)}.

    Port of MATPOWER 8.1 C{dImis_dV}.
    """
    V = np.asarray(V).ravel()
    Sbus = np.asarray(Sbus).ravel()
    n = len(V)
    sparse = issparse(Ybus)
    ib = np.arange(n)

    def diag(d):
        return csr_matrix((d, (ib, ib)), (n, n)) if sparse else np.diag(d)

    if vcart:
        diagSV2c = diag(np.conj(Sbus / V**2))
        return Ybus + diagSV2c, 1j * (Ybus - diagSV2c)

    Vm = np.abs(V)
    Ibus = np.conj(Sbus / V)
    dImis_dVa = 1j * (Ybus @ diag(V) - diag(Ibus))
    dImis_dVm = Ybus @ diag(V / Vm) + diag(Ibus / Vm)
    return dImis_dVa, dImis_dVm
