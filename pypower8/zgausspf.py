# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER).
# pypower8 port Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Solves the power flow using the Implicit Z-bus Gauss method (MATPOWER 8.1 `zgausspf`)

The voltages at the PV and PQ buses solve `Y22 V2 = I2 - Y21 V1`, where
`Y22` is factored once and `I2` is the current injection implied by the
present voltages. Reactive injections at PV buses are corrected each
iteration with the fast-decoupled `B''` sensitivity of voltage magnitude to
reactive power (MATPOWER `pv_method` 2, the default).

Caveats
-------

  - Only the complex formulation and PV method 2 of MATPOWER are ported.

  - The method stops early when the voltage update exceeds 1 p.u.
    (divergence).

References
----------

  - MATPOWER 8.1 `lib/zgausspf.m`.
"""

import numpy as np
from scipy.sparse.linalg import splu

from pypower8._common import as_index, submatrix, write
from pypower8.ppoption import ppoption

def zgausspf(Ybus, Sbus, V0, ref, pv, pq, Bpp=None, ppopt=None):
    """Solves the power flow using the Implicit Z-bus Gauss method

    Arguments
    ---------

      - `Ybus`: bus admittance matrix
      - `Sbus`: vector of complex bus power injections (p.u.)
      - `V0`: initial bus voltages
      - `ref`, `pv`, `pq`: bus indices of the reference, PV, and PQ buses
      - `Bpp`: fast-decoupled `B''` matrix (FDBX), needed when there are PV buses
      - `ppopt`: options (`PF_TOL`, `PF_MAX_IT_ZG`, `VERBOSE`)

    Returns
    -------

      - `V`: bus voltages
      - `converged`: 1 if converged, else 0
      - `i`: number of iterations
    """
    ppopt = ppoption(ppopt)
    tol = ppopt["PF_TOL"]
    max_it = ppopt["PF_MAX_IT_ZG"]
    verbose = ppopt["VERBOSE"]
    ref, pv, pq = as_index(ref), as_index(pv), as_index(pq)

    V = np.array(V0, dtype=complex)
    Sbus = np.array(Sbus, dtype=complex)
    npv, npq = len(pv), len(pq)
    pvpq = np.r_[pv, pq]
    converged, i, max_dV = 0, 0, 0.0

    Y21_V1 = submatrix(Ybus, pvpq, ref) @ V[ref]
    Y22 = splu(submatrix(Ybus, pvpq, pvpq).tocsc())

    if npv:
        if Bpp is None:
            raise ValueError("zgausspf: Bpp is required when there are PV buses")
        Bpp = Bpp.tocsr()
        Vmpv0 = np.abs(V0[pv])
        Bpp_pq = splu(submatrix(Bpp, pq, pq).tocsc()) if npq else None
        Bpp_pq_pv = submatrix(Bpp, pq, pv)
        Bpp_pv_pq = submatrix(Bpp, pv, pq)
        Bpp_pv_pv = submatrix(Bpp, pv, pv)
        Ybus_pv = Ybus.tocsr()[pv, :]

    if verbose > 1:
        write("\n it      dV (p.u.)    max abs(S) mismatch (p.u.)    max V mismatch (PV) (p.u.) ")
        write("\n----    -----------  ----------------------------  ----------------------------")

    while not converged and i < max_it:
        i += 1
        Vp = V.copy()

        if npv: # update Q injections at PV buses from the voltage mismatch
            dV = Vmpv0 - np.abs(V[pv])
            max_dV = float(np.max(np.abs(dV)))
            Qpv = np.imag(V[pv] * np.conj(Ybus_pv @ V))
            Sbus[pv] = Sbus[pv].real + 1j * Qpv
            dQ = Bpp_pv_pv @ dV
            if npq:
                dVpq = Bpp_pq.solve(-(Bpp_pq_pv @ dV))
                dQ = dQ + Bpp_pv_pq @ dVpq
            Sbus[pv] = Sbus[pv] + 1j * dQ

        I2 = np.conj(Sbus[pvpq] / V[pvpq])
        V[pvpq] = Y22.solve(I2 - Y21_V1)

        normV = np.linalg.norm(np.r_[np.angle(V) - np.angle(Vp), np.abs(V) - np.abs(Vp)], np.inf)
        Smis = Sbus[pvpq] - V[pvpq] * np.conj(I2)
        normS = np.linalg.norm(np.r_[Smis.real, Smis[npv:].imag], np.inf) if len(pvpq) else 0.0
        if verbose > 1:
            write(f"\n{i:3d}     {normV:10.3e}             {normS:10.3e}                  {max_dV:10.3e}")
        if normS < tol:
            converged = 1
            if verbose:
                write(f"\nImplicit Z-bus Gauss power flow converged in {i} iterations.\n")
        if normV > 1: # diverging
            break

    if verbose and not converged:
        if i == max_it:
            write(f"\nImplicit Z-bus Gauss power flow did not converge in {i} iterations.\n")
        else:
            write(f"\nImplicit Z-bus Gauss power flow diverged in {i} iterations.\n")
    return V, converged, i
