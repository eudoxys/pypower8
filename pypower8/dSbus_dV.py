# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Computes partial derivatives of power injection w.r.t. voltage.
"""

import numpy as np
from scipy.sparse import issparse

from pypower8._jacobian import YbusPattern


def dSbus_dV(Ybus, V, vcart=False):
    """Computes partial derivatives of power injection w.r.t. voltage.

    Returns two matrices containing partial derivatives of the complex bus
    power injections w.r.t voltage magnitude and voltage angle respectively
    (for all buses), in that order, as PYPOWER does (MATPOWER returns them
    in the other order). If C{Ybus} is a sparse matrix, the return values
    will be also. The following explains the expressions used to form the
    matrices::

        S = diag(V) * conj(Ibus) = diag(conj(Ibus)) * V

    Partials of S w.r.t. voltage magnitudes::
        dS/dVm = diag(V) * conj(Ybus * diag(V / abs(V)))
                                        + conj(diag(Ibus)) * diag(V / abs(V))

    Partials of S w.r.t. voltage angles::
        dS/dVa = j * diag(V) * conj(diag(Ibus) - Ybus * diag(V))

    With C{vcart=True} (MATPOWER 8.1), returns instead the partial
    derivatives w.r.t. the real and imaginary parts of the voltage, in that
    order::

        dS/dVr = conj(diag(Ibus)) + diag(V) * conj(Ybus)
        dS/dVi = j * (conj(diag(Ibus)) - diag(V) * conj(Ybus))

    For sparse C{Ybus}, the results have the sparsity pattern of C{Ybus}
    with every diagonal element stored.

    For more details on the derivations behind the derivative code used
    in PYPOWER information, see:

    [TN2]  R. D. Zimmerman, "AC Power Flows, Generalized OPF Costs and
    their Derivatives using Complex Matrix Notation", MATPOWER
    Technical Note 2, February 2010.

    @author: Ray Zimmerman (PSERC Cornell)
    """
    V = np.asarray(V).ravel()
    if issparse(Ybus):
        pattern = YbusPattern(Ybus)
        if vcart:
            dVr, dVi = pattern.dS_dV_cart(V)
            return pattern.matrix(dVr), pattern.matrix(dVi)
        dVa, dVm = pattern.dS_dV_polar(V)
        return pattern.matrix(dVm), pattern.matrix(dVa)

    Ybus = np.asarray(Ybus)
    Ibus = Ybus @ V
    diagV = np.diag(V)
    diagIbus = np.diag(Ibus)
    if vcart:
        dS_dVr = np.conj(diagIbus) + diagV @ np.conj(Ybus)
        dS_dVi = 1j * (np.conj(diagIbus) - diagV @ np.conj(Ybus))
        return dS_dVr, dS_dVi
    diagVnorm = np.diag(V / np.abs(V))
    dS_dVm = diagV @ np.conj(Ybus @ diagVnorm) + np.conj(diagIbus) @ diagVnorm
    dS_dVa = 1j * diagV @ np.conj(diagIbus - Ybus @ diagV)
    return dS_dVm, dS_dVa
