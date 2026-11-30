# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""@private Newton power flow formulations of MATPOWER 8.1 other than
power balance with polar voltages (which is `newtonpf`)

Each formulation is a port of the MATPOWER 8.1 function of the same name.
They share one iteration loop, `solve()`.
"""

import numpy as np
from scipy.sparse import csr_matrix, bmat

from pypower8.ppoption import ppoption
from pypower8._common import sbus_fcn, linsolve, write, as_index, submatrix
from pypower8.dSbus_dV import dSbus_dV
from pypower8.dImis_dV import dImis_dV


def _sp(rows, cols, vals, shape):
    return csr_matrix((vals, (rows, cols)), shape)


class _Formulation:
    """State and equations of one Newton formulation"""
    name = ""
    label = "max P & Q mismatch (p.u.)"

    def __init__(self, Ybus, Sbus, V, pv, pq):
        self.Y = Ybus.tocsr()
        self.Sbus = Sbus
        self.V = V
        self.pv, self.pq = pv, pq
        self.npv, self.npq = len(pv), len(pq)
        self.n = len(V)
        self.Vm = np.abs(V)
        self.Va = np.angle(V)

    def F(self):
        raise NotImplementedError
    def J(self):
        raise NotImplementedError
    def update(self, dx):
        raise NotImplementedError


class S_cart(_Formulation):
    """Power balance, cartesian voltage (`newtonpf_S_cart`)"""
    name = "power balance, cartesian"

    def __init__(self, *args):
        super().__init__(*args)
        self.Vmpv = self.Vm[self.pv]
        self.pqpv = np.r_[self.pq, self.pv]

    def F(self):
        V, pv, pq = self.V, self.pv, self.pq
        mis = V * np.conj(self.Y @ V) - self.Sbus(self.Vm)
        return np.r_[mis[self.pqpv].real, mis[pq].imag,
                     (V[pv] * np.conj(V[pv])).real - self.Vmpv**2]

    def J(self):
        V, pv, pq, npv, npq = self.V, self.pv, self.pq, self.npv, self.npq
        dSbus_dVr, dSbus_dVi = dSbus_dV(self.Y, V, vcart=True)
        dV2_dVr = _sp(np.arange(npv), npq + np.arange(npv), 2 * V[pv].real, (npv, npv + npq))
        dV2_dVi = _sp(np.arange(npv), npq + np.arange(npv), 2 * V[pv].imag, (npv, npv + npq))
        pqpv = self.pqpv
        return bmat([
            [submatrix(dSbus_dVr, pqpv, pqpv).real, submatrix(dSbus_dVi, pqpv, pqpv).real],
            [submatrix(dSbus_dVr, pq, pqpv).imag, submatrix(dSbus_dVi, pq, pqpv).imag],
            [dV2_dVr, dV2_dVi]], format="csc")

    def update(self, dx):
        npv, npq, pv, pq = self.npv, self.npq, self.pv, self.pq
        j1, j2 = 0, npq
        j3, j4 = j2, j2 + npv
        j5, j6 = j4, j4 + npq
        j7, j8 = j6, j6 + npv
        if npv:
            self.V[pv] = self.V[pv] + dx[j3:j4] + 1j * dx[j7:j8]
        if npq:
            self.V[pq] = self.V[pq] + dx[j1:j2] + 1j * dx[j5:j6]


class S_hybrid(_Formulation):
    """Power balance, hybrid voltage (`newtonpf_S_hybrid`)"""
    name = "power balance, hybrid"

    def F(self):
        V, pq = self.V, self.pq
        mis = V * np.conj(self.Y @ V) - self.Sbus(self.Vm)
        return np.r_[mis[np.r_[pq, self.pv]].real, mis[pq].imag]

    def J(self):
        V, pv, pq, npv = self.V, self.pv, self.pq, self.npv
        dSbus_dVr, dSbus_dVi = dSbus_dV(self.Y, V, vcart=True)
        dSbus_dVi = dSbus_dVi.tolil()
        if npv:
            dVr_pv = dSbus_dVr.tocsc()[:, pv]
            dVi_pv = dSbus_dVi.tocsc()[:, pv]
            dSbus_dVi[:, pv] = dVi_pv @ _sp(np.arange(npv), np.arange(npv), V[pv].real, (npv, npv)) - \
                dVr_pv @ _sp(np.arange(npv), np.arange(npv), V[pv].imag, (npv, npv))
        dSbus_dVi = dSbus_dVi.tocsr()
        pqpv, pvpq = np.r_[pq, pv], np.r_[pv, pq]
        return bmat([
            [submatrix(dSbus_dVr, pqpv, pq).real, submatrix(dSbus_dVi, pqpv, pvpq).real],
            [submatrix(dSbus_dVr, pq, pq).imag, submatrix(dSbus_dVi, pq, pvpq).imag]],
            format="csc")

    def update(self, dx):
        npv, npq, pv, pq, V = self.npv, self.npq, self.pv, self.pq, self.V
        Va, Vm = self.Va, self.Vm
        j1, j2 = 0, npq
        j3, j4 = j2, j2 + npv
        j5, j6 = j4, j4 + npq
        if npv:
            Va[pv] = Va[pv] + dx[j3:j4]
        if npq:
            Vm[pq] = Vm[pq] + (V[pq].real / Vm[pq]) * dx[j1:j2] \
                + (V[pq].imag / Vm[pq]) * dx[j5:j6]
            Va[pq] = Va[pq] + (V[pq].real / Vm[pq]**2) * dx[j5:j6] \
                - (V[pq].imag / Vm[pq]**2) * dx[j1:j2]
        self.set_polar()

    def set_polar(self):
        """Set V from Vm and Va, then Vm and Va from V (wrap around)"""
        self.V = self.Vm * np.exp(1j * self.Va)
        self.Vm = np.abs(self.V)
        self.Va = np.angle(self.V)


class _Current(_Formulation):
    """Current balance formulations: PV bus Q is a variable"""
    label = "max Ir & Ii mismatch (p.u.)"

    def __init__(self, *args):
        super().__init__(*args)
        pv, V = self.pv, self.V
        self.Sb = np.array(self.Sbus(self.Vm), dtype=complex)
        if self.npv:
            self.Sb[pv] = self.Sb[pv].real + 1j * \
                (V[pv] * np.conj(self.Y[pv, :] @ V)).imag
        self.pvpq = np.r_[pv, self.pq]

    def mis(self):
        """Current balance mismatch"""
        return self.Y @ self.V - np.conj(self.Sb / self.V)

    def update_Q(self, dQ):
        """Update the reactive injections at PV buses"""
        pv = self.pv
        self.Sb[pv] = self.Sb[pv].real + 1j * (self.Sb[pv].imag + dQ)

    def set_polar(self):
        """Set V from Vm and Va, then Vm and Va from V (wrap around)"""
        self.V = self.Vm * np.exp(1j * self.Va)
        self.Vm = np.abs(self.V)
        self.Va = np.angle(self.V)


class I_polar(_Current):
    """Current balance, polar voltage (`newtonpf_I_polar`)"""
    name = "current balance, polar"

    def F(self):
        mis = self.mis()
        return np.r_[mis[self.pvpq].real, mis[self.pvpq].imag]

    def J(self):
        V, pv, n, pvpq = self.V, self.pv, self.n, self.pvpq
        dImis_dVa, dImis_dVm = dImis_dV(self.Sb, self.Y, V)
        dImis_dVm = dImis_dVm.tolil()
        if self.npv:
            dImis_dVm[:, pv] = _sp(pv, pv, 1j / np.conj(V[pv]), (n, n)).tocsc()[:, pv]
        dImis_dVm = dImis_dVm.tocsr()
        A = submatrix(dImis_dVa, pvpq, pvpq)
        B = submatrix(dImis_dVm, pvpq, pvpq)
        return bmat([[A.real, B.real], [A.imag, B.imag]], format="csc")

    def update(self, dx):
        npv, npq, pv, pq = self.npv, self.npq, self.pv, self.pq
        Va, Vm = self.Va, self.Vm
        j1, j2 = 0, npv
        j3, j4 = j2, j2 + npq
        j5, j6 = j4, j4 + npv
        j7, j8 = j6, j6 + npq
        if npv:
            Va[pv] = Va[pv] + dx[j1:j2]
            self.update_Q(dx[j5:j6])
        if npq:
            Va[pq] = Va[pq] + dx[j3:j4]
            Vm[pq] = Vm[pq] + dx[j7:j8]
        self.set_polar()


class I_cart(_Current):
    """Current balance, cartesian voltage (`newtonpf_I_cart`)"""
    name = "current balance, cartesian"

    def __init__(self, *args):
        super().__init__(*args)
        self.Vmpv = self.Vm[self.pv]

    def F(self):
        V, pv = self.V, self.pv
        mis = self.mis()
        return np.r_[mis[self.pvpq].real, mis[self.pvpq].imag,
                     (V[pv] * np.conj(V[pv])).real - self.Vmpv**2]

    def J(self):
        V, pv, pq, n, npv, npq, pvpq = self.V, self.pv, self.pq, self.n, self.npv, self.npq, self.pvpq
        pqpv = np.r_[pq, pv]
        dImis_dQ = _sp(pv, pv, 1j / np.conj(V[pv]), (n, n))
        dV2_dVr = _sp(np.arange(npv), npq + np.arange(npv), 2 * V[pv].real, (npv, npv + npq))
        dV2_dVi = _sp(np.arange(npv), npq + np.arange(npv), 2 * V[pv].imag, (npv, npv + npq))
        dImis_dVr, dImis_dVi = dImis_dV(self.Sb, self.Y, V, vcart=True)
        Q = submatrix(dImis_dQ, pvpq, pv)
        R = submatrix(dImis_dVr, pvpq, pqpv)
        I = submatrix(dImis_dVi, pvpq, pqpv)
        return bmat([
            [Q.real, R.real, I.real],
            [Q.imag, R.imag, I.imag],
            [csr_matrix((npv, npv)), dV2_dVr, dV2_dVi]], format="csc")

    def update(self, dx):
        npv, npq, pv, pq = self.npv, self.npq, self.pv, self.pq
        j1, j2 = 0, npv
        j3, j4 = j2, j2 + npq
        j5, j6 = j4, j4 + npv
        j7, j8 = j6, j6 + npq
        j9, j10 = j8, j8 + npv
        if npv:
            self.V[pv] = self.V[pv] + dx[j5:j6] + 1j * dx[j9:j10]
            self.update_Q(dx[j1:j2])
        if npq:
            self.V[pq] = self.V[pq] + dx[j3:j4] + 1j * dx[j7:j8]


class I_hybrid(_Current):
    """Current balance, hybrid voltage (`newtonpf_I_hybrid`)"""
    name = "current balance, hybrid"

    def F(self):
        mis = self.mis()
        return np.r_[mis[self.pvpq].real, mis[self.pvpq].imag]

    def J(self):
        V, pv, n, npv, pvpq = self.V, self.pv, self.n, self.npv, self.pvpq
        dImis_dQ = _sp(np.arange(n), np.arange(n), 1j / np.conj(V), (n, n))
        dImis_dVr, dImis_dVi = dImis_dV(self.Sb, self.Y, V, vcart=True)
        dImis_dVr = dImis_dVr.tolil()
        dImis_dVi = dImis_dVi.tolil()
        if npv:
            dVr_pv = dImis_dVr.tocsc()[:, pv]
            dVi_pv = dImis_dVi.tocsc()[:, pv]
            dImis_dVi[:, pv] = dVi_pv @ _sp(np.arange(npv), np.arange(npv), V[pv].real, (npv, npv)) - \
                dVr_pv @ _sp(np.arange(npv), np.arange(npv), V[pv].imag, (npv, npv))
            dImis_dVr[:, pv] = dImis_dQ.tocsc()[:, pv]
        A = submatrix(dImis_dVr.tocsr(), pvpq, pvpq)
        B = submatrix(dImis_dVi.tocsr(), pvpq, pvpq)
        return bmat([[A.real, B.real], [A.imag, B.imag]], format="csc")

    def update(self, dx):
        npv, npq, pv, pq, V = self.npv, self.npq, self.pv, self.pq, self.V
        Va, Vm = self.Va, self.Vm
        j1, j2 = 0, npv
        j3, j4 = j2, j2 + npq
        j5, j6 = j4, j4 + npv
        j7, j8 = j6, j6 + npq
        if npv:
            Va[pv] = Va[pv] + dx[j5:j6]
            self.update_Q(dx[j1:j2])
        if npq:
            Vm[pq] = Vm[pq] + (V[pq].real / Vm[pq]) * dx[j3:j4] \
                + (V[pq].imag / Vm[pq]) * dx[j7:j8]
            Va[pq] = Va[pq] + (V[pq].real / Vm[pq]**2) * dx[j7:j8] \
                - (V[pq].imag / Vm[pq]**2) * dx[j3:j4]
        self.set_polar()


def solve(formulation, Ybus, Sbus, V0, ref, pv, pq, ppopt=None):
    """Newton iterations for one of the formulations above"""
    if ppopt is None:
        ppopt = ppoption()
    tol = ppopt['PF_TOL']
    max_it = ppopt['PF_MAX_IT']
    verbose = ppopt['VERBOSE']
    lin_solver = ppopt.get('PF_NR_LIN_SOLVER', '')

    Sbus = sbus_fcn(Sbus)
    pv, pq = as_index(pv), as_index(pq)
    V = np.array(V0, dtype=complex).ravel()
    state = formulation(Ybus, Sbus, V, pv, pq)
    converged = False
    i = 0

    F = state.F()
    normF = np.max(np.abs(F), initial=0)
    if verbose > 1:
        write('\n it   %s' % state.label)
        write('\n----  ---------------------------')
        write('\n%3d        %10.3e' % (i, normF))
    if normF < tol:
        converged = True
        if verbose > 1:
            write('\nConverged!\n')

    while not converged and i < max_it and len(F):
        i = i + 1
        dx = linsolve(state.J(), -F, lin_solver)
        if not np.all(np.isfinite(dx)):
            break
        state.update(dx)
        F = state.F()
        normF = np.max(np.abs(F), initial=0)
        if verbose > 1:
            write('\n%3d        %10.3e' % (i, normF))
        if normF < tol:
            converged = True
            if verbose:
                write("\nNewton's method power flow (%s) converged in %d "
                      "iterations.\n" % (state.name, i))

    if verbose and not converged:
        write("\nNewton's method power flow (%s) did not converge in %d "
              "iterations.\n" % (state.name, i))

    return state.V, converged, i
