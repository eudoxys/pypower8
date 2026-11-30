# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Solves the power flow using a Gauss-Seidel method.
"""

import numpy as np

from pypower8.ppoption import ppoption
from pypower8._common import sbus_fcn, write, as_index


def gausspf(Ybus, Sbus, V0, ref, pv, pq, ppopt=None):
    """Solves the power flow using a Gauss-Seidel method.

    Solves for bus voltages given the full system admittance matrix (for
    all buses), the complex bus power injection vector (for all buses),
    the initial vector of complex bus voltages, and column vectors with
    the lists of bus indices for the swing bus, PV buses, and PQ buses,
    respectively. The bus voltage vector contains the set point for
    generator (including ref bus) buses, and the reference angle of the
    swing bus, as well as an initial guess for remaining magnitudes and
    angles. C{ppopt} is a PYPOWER options vector which can be used to
    set the termination tolerance, maximum number of iterations, and
    output options (see C{ppoption} for details). Uses default
    options if this parameter is not given. Returns the final complex
    voltages, a flag which indicates whether it converged or not, and
    the number of iterations performed.

    Port of MATPOWER 8.1 C{gausspf} (constant power loads only: a callable
    C{Sbus} is evaluated at 1 p.u. voltage). Differences from PYPOWER
    5.1.16: each bus update reads the stored row of C{Ybus} directly
    instead of slicing the sparse matrix, which gives the same iterates
    much faster; the iterations stop, unconverged, when the mismatch is
    not finite.

    @see: L{runpf}

    @author: Ray Zimmerman (PSERC Cornell)
    @author: Alberto Borghetti (University of Bologna, Italy)
    """
    ## default arguments
    if ppopt is None:
        ppopt = ppoption()

    ## options
    tol     = ppopt['PF_TOL']
    max_it  = ppopt['PF_MAX_IT_GS']
    verbose = ppopt['VERBOSE']

    ## initialize
    Sbus = np.array(sbus_fcn(Sbus)(None), dtype=complex)
    pv, pq = as_index(pv), as_index(pq)
    pvpq = np.r_[pv, pq]
    converged = False
    i = 0
    V = np.array(V0, dtype=complex).ravel()
    Vm = np.abs(V)
    Ybus = Ybus.tocsr()
    Ybus.sum_duplicates()

    ## evaluate F(x0)
    mis = V * np.conj(Ybus @ V) - Sbus
    F = np.r_[mis[pvpq].real, mis[pq].imag]

    ## check tolerance
    normF = np.max(np.abs(F), initial=0)
    if verbose > 1:
        write('\n it    max P & Q mismatch (p.u.)')
        write('\n----  ---------------------------')
        write('\n%3d        %10.3e' % (i, normF))
    if normF < tol:
        converged = True
        if verbose > 1:
            write('\nConverged!\n')

    ## stored rows of Ybus for the buses that are updated
    indptr, indices, data = Ybus.indptr, Ybus.indices, Ybus.data
    def rows(buses):
        out = []
        for k in buses:
            lo, hi = indptr[k], indptr[k + 1]
            idx = indices[lo:hi]
            d = data[lo:hi]
            Ykk = d[idx == k].sum()
            out.append((int(k), idx, d, Ykk))
        return out
    pq_rows = rows(pq)
    pv_rows = rows(pv)

    ## do Gauss-Seidel iterations
    while not converged and i < max_it:
        ## update iteration counter
        i = i + 1

        ## update voltage
        ## at PQ buses
        for k, idx, d, Ykk in pq_rows:
            V[k] = V[k] + (np.conj(Sbus[k] / V[k]) - d @ V[idx]) / Ykk

        ## at PV buses
        if len(pv):
            for k, idx, d, Ykk in pv_rows:
                Sbus[k] = Sbus[k].real + 1j * (V[k] * np.conj(d @ V[idx])).imag
                V[k] = V[k] + (np.conj(Sbus[k] / V[k]) - d @ V[idx]) / Ykk
            V[pv] = Vm[pv] * V[pv] / np.abs(V[pv])

        ## evalute F(x)
        mis = V * np.conj(Ybus @ V) - Sbus
        F = np.r_[mis[pv].real, mis[pq].real, mis[pq].imag]

        ## check for convergence
        normF = np.max(np.abs(F), initial=0)
        if verbose > 1:
            write('\n%3d        %10.3e' % (i, normF))
        if normF < tol:
            converged = True
            if verbose:
                write('\nGauss-Seidel power flow converged in %d '
                      'iterations.\n' % i)
        elif not np.isfinite(normF):
            break

    if verbose:
        if not converged:
            write('Gauss-Seidel power flow did not converge in %d '
                  'iterations.' % i)

    return V, converged, i
