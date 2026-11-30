# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Solves the power flow using a fast decoupled method.
"""

import numpy as np
from scipy.sparse import csc_matrix
from scipy.sparse.linalg import splu

from pypower8.ppoption import ppoption
from pypower8._common import sbus_fcn, write, as_index


def _factor(B):
    if B.shape[0] == 0:
        return None
    try:
        return splu(csc_matrix(B))
    except RuntimeError: # exactly singular
        return False


def fdpf(Ybus, Sbus, V0, Bp, Bpp, ref, pv, pq, ppopt=None):
    """Solves the power flow using a fast decoupled method.

    Solves for bus voltages given the full system admittance matrix (for
    all buses), the complex bus power injection vector (for all buses),
    the initial vector of complex bus voltages, the FDPF matrices B prime
    and B double prime, and column vectors with the lists of bus indices
    for the swing bus, PV buses, and PQ buses, respectively. The bus voltage
    vector contains the set point for generator (including ref bus)
    buses, and the reference angle of the swing bus, as well as an initial
    guess for remaining magnitudes and angles. C{ppopt} is a PYPOWER options
    vector which can be used to set the termination tolerance, maximum
    number of iterations, and output options (see L{ppoption} for details).
    Uses default options if this parameter is not given. Returns the
    final complex voltages, a flag which indicates whether it converged
    or not, and the number of iterations performed.

    Port of MATPOWER 8.1 C{fdpf}: C{Sbus} may be a vector or a function of
    the voltage magnitudes (ZIP loads). Differences from PYPOWER 5.1.16:
    a singular B prime or B double prime matrix ends the solve unconverged
    instead of raising an exception; the iterations stop, unconverged, when
    the mismatch is not finite.

    @see: L{runpf}

    @author: Ray Zimmerman (PSERC Cornell)
    """
    if ppopt is None:
        ppopt = ppoption()

    ## options
    tol     = ppopt['PF_TOL']
    max_it  = ppopt['PF_MAX_IT_FD']
    verbose = ppopt['VERBOSE']

    ## initialize
    Sbus = sbus_fcn(Sbus)
    pv, pq = as_index(pv), as_index(pq)
    pvpq = np.r_[pv, pq]
    converged = False
    i = 0
    V = np.array(V0, dtype=complex).ravel()
    Va = np.angle(V)
    Vm = np.abs(V)
    Ybus = Ybus.tocsr()

    ## evaluate initial mismatch
    mis = (V * np.conj(Ybus @ V) - Sbus(Vm)) / Vm
    P = mis[pvpq].real
    Q = mis[pq].imag

    ## check tolerance
    normP = np.max(np.abs(P), initial=0)
    normQ = np.max(np.abs(Q), initial=0)
    if verbose > 1:
        write('\niteration     max mismatch (p.u.)  ')
        write('\ntype   #        P            Q     ')
        write('\n---- ----  -----------  -----------')
        write('\n  -  %3d   %10.3e   %10.3e' % (i, normP, normQ))
    if normP < tol and normQ < tol:
        converged = True
        if verbose > 1:
            write('\nConverged!\n')

    ## reduce B matrices and factor them once
    if not converged:
        Bp = Bp.tocsr()[pvpq, :].tocsc()[:, pvpq]
        Bpp = Bpp.tocsr()[pq, :].tocsc()[:, pq]
        LUp = _factor(Bp)
        LUpp = _factor(Bpp)
        if LUp is False or LUpp is False:
            if verbose:
                write('\nFast-decoupled power flow: singular B matrix.\n')
            max_it = 0

    ## do P and Q iterations
    while not converged and i < max_it:
        ## update iteration counter
        i = i + 1

        ##-----  do P iteration, update Va  -----
        if LUp is not None:
            dVa = -LUp.solve(P)
            Va[pvpq] = Va[pvpq] + dVa
        V = Vm * np.exp(1j * Va)

        ## evaluate mismatch
        mis = (V * np.conj(Ybus @ V) - Sbus(Vm)) / Vm
        P = mis[pvpq].real
        Q = mis[pq].imag
        normP = np.max(np.abs(P), initial=0)
        normQ = np.max(np.abs(Q), initial=0)
        if verbose > 1:
            write('\n  P  %3d   %10.3e   %10.3e' % (i, normP, normQ))
        if normP < tol and normQ < tol:
            converged = True
            if verbose:
                write('\nFast-decoupled power flow converged in %d '
                      'P-iterations and %d Q-iterations.\n' % (i, i - 1))
            break
        if not (np.isfinite(normP) and np.isfinite(normQ)):
            break

        ##-----  do Q iteration, update Vm  -----
        if LUpp is not None:
            dVm = -LUpp.solve(Q)
            Vm[pq] = Vm[pq] + dVm
        V = Vm * np.exp(1j * Va)

        ## evalute mismatch
        mis = (V * np.conj(Ybus @ V) - Sbus(Vm)) / Vm
        P = mis[pvpq].real
        Q = mis[pq].imag
        normP = np.max(np.abs(P), initial=0)
        normQ = np.max(np.abs(Q), initial=0)
        if verbose > 1:
            write('\n  Q  %3d   %10.3e   %10.3e' % (i, normP, normQ))
        if normP < tol and normQ < tol:
            converged = True
            if verbose:
                write('\nFast-decoupled power flow converged in %d '
                      'P-iterations and %d Q-iterations.\n' % (i, i))
            break
        if not (np.isfinite(normP) and np.isfinite(normQ)):
            break

    if verbose:
        if not converged:
            write('\nFast-decoupled power flow did not converge in %d '
                  'iterations.\n' % i)

    return V, converged, i
