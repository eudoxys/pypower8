# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Solves the power flow using a full Newton's method.
"""

import numpy as np

from pypower8.ppoption import ppoption
from pypower8._common import sbus_fcn, dSd_dVm, linsolve, write, as_index
from pypower8._jacobian import YbusPattern, BlockJacobian


def _norm_inf(F):
    return np.max(np.abs(F)) if len(F) else 0.0


def newtonpf(Ybus, Sbus, V0, ref, pv, pq, ppopt=None):
    """Solves the power flow using a full Newton's method.

    Solves for bus voltages given the full system admittance matrix (for
    all buses), the complex bus power injection vector (for all buses),
    the initial vector of complex bus voltages, and column vectors with
    the lists of bus indices for the swing bus, PV buses, and PQ buses,
    respectively. The bus voltage vector contains the set point for
    generator (including ref bus) buses, and the reference angle of the
    swing bus, as well as an initial guess for remaining magnitudes and
    angles. C{ppopt} is a PYPOWER options vector which can be used to
    set the termination tolerance, maximum number of iterations, and
    output options (see L{ppoption} for details). Uses default options if
    this parameter is not given. Returns the final complex voltages, a
    flag which indicates whether it converged or not, and the number of
    iterations performed.

    This is the power balance, polar voltage formulation of MATPOWER 8.1
    (C{newtonpf}). C{Sbus} is either a vector (as in PYPOWER) or a
    function of the voltage magnitudes (as in MATPOWER 8.1, for ZIP loads;
    see L{makeSbus.SbusFcn}).

    Differences from PYPOWER 5.1.16: the Jacobian is filled directly on the
    sparsity pattern of C{Ybus} instead of being cut out of the full
    derivative matrices; the iterations stop, unconverged, as soon as the
    Newton step is not finite (a singular Jacobian), instead of running to
    the iteration limit with C{nan} voltages.

    @see: L{runpf}

    @author: Ray Zimmerman (PSERC Cornell)
    @author: Richard Lincoln
    """
    ## default arguments
    if ppopt is None:
        ppopt = ppoption()

    ## options
    tol     = ppopt['PF_TOL']
    max_it  = ppopt['PF_MAX_IT']
    verbose = ppopt['VERBOSE']
    lin_solver = ppopt.get('PF_NR_LIN_SOLVER', '')

    ## initialize
    Sbus = sbus_fcn(Sbus)
    pv, pq = as_index(pv), as_index(pq)
    converged = False
    i = 0
    V = np.array(V0, dtype=complex).ravel()
    Va = np.angle(V)
    Vm = np.abs(V)

    ## set up indexing for updating V
    pvpq = np.r_[pv, pq]
    npv = len(pv)
    npq = len(pq)
    j1 = 0;         j2 = npv           ## j1:j2 - V angle of pv buses
    j3 = j2;        j4 = j2 + npq      ## j3:j4 - V angle of pq buses
    j5 = j4;        j6 = j4 + npq      ## j5:j6 - V mag of pq buses
    nx = j6

    pattern = YbusPattern(Ybus)
    Y = pattern.Y

    ## evaluate F(x0)
    Ibus = Y @ V
    mis = V * np.conj(Ibus) - Sbus(Vm)
    F = np.r_[mis[pvpq].real, mis[pq].imag]

    ## check tolerance
    normF = _norm_inf(F)
    if verbose > 1:
        write('\n it    max P & Q mismatch (p.u.)')
        write('\n----  ---------------------------')
        write('\n%3d        %10.3e' % (i, normF))
    if normF < tol:
        converged = True
        if verbose > 1:
            write('\nConverged!\n')

    ## Jacobian structure: parts 0..3 are real(dS/dVa), real(dS/dVm),
    ## imag(dS/dVa), imag(dS/dVm)
    if not converged and nx > 0:
        jac = BlockJacobian(pattern, [
            (0, pvpq, pvpq, 0, 0),
            (1, pvpq, pq, 0, npv + npq),
            (2, pq, pvpq, npv + npq, 0),
            (3, pq, pq, npv + npq, npv + npq),
            ], nx, nx)

    ## do Newton iterations
    while not converged and i < max_it and nx > 0:
        ## update iteration counter
        i = i + 1

        ## evaluate Jacobian
        dVa, dVm = pattern.dS_dV_polar(V, Ibus)
        dSd = dSd_dVm(Sbus, Vm)
        if dSd is not None:
            dVm[pattern.diag] += dSd
        J = jac.fill(np.concatenate([dVa.real, dVm.real, dVa.imag, dVm.imag]))

        ## compute update step
        dx = linsolve(J, -F, lin_solver)
        if not np.all(np.isfinite(dx)):
            if verbose:
                write('\nNewton\'s method power flow: singular Jacobian at iteration %d.' % i)
            break

        ## update voltage
        if npv:
            Va[pv] = Va[pv] + dx[j1:j2]
        if npq:
            Va[pq] = Va[pq] + dx[j3:j4]
            Vm[pq] = Vm[pq] + dx[j5:j6]
        V = Vm * np.exp(1j * Va)
        Vm = np.abs(V)            ## update Vm and Va again in case
        Va = np.angle(V)          ## we wrapped around with a negative Vm

        ## evaluate F(x)
        Ibus = Y @ V
        mis = V * np.conj(Ibus) - Sbus(Vm)
        F = np.r_[mis[pvpq].real, mis[pq].imag]

        ## check for convergence
        normF = _norm_inf(F)
        if verbose > 1:
            write('\n%3d        %10.3e' % (i, normF))
        if normF < tol:
            converged = True
            if verbose:
                write("\nNewton's method power flow (power balance, polar) "
                      "converged in %d iterations.\n" % i)

    if verbose:
        if not converged:
            write("\nNewton's method power flow (power balance, polar) "
                  "did not converge in %d iterations.\n" % i)

    return V, converged, i
