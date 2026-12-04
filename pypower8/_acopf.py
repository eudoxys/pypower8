# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""@private AC OPF cost, constraint, and Hessian evaluation for the PIPS
solver (`pipsopf_solver`)

PYPOWER 5 evaluates the constraints and Hessian of the AC OPF
(`opf_consfcn`, `opf_hessfcn`) with general sparse matrix products, LIL
assignments, and block stacking at every interior point iteration. Here the
same quantities (MATPOWER 8.1 `opf_power_balance_fcn`/`_hess`,
`opf_branch_flow_fcn`/`_hess`, and `opf_gen_cost_fcn`) are computed on
the stored elements of `Ybus` and per branch, and scattered into sparse
matrices whose structure is computed once per solve.

Math: R. D. Zimmerman, "AC Power Flows, Generalized OPF Costs and their
Derivatives using Complex Matrix Notation", MATPOWER Technical Note 2.
"""

import numpy as np
from scipy.sparse import csr_matrix, csc_matrix, issparse

from pypower8.idx_bus import PD, QD
from pypower8.idx_gen import GEN_BUS
from pypower8.idx_brch import F_BUS, T_BUS, RATE_A
from pypower8.idx_cost import MODEL, POLYNOMIAL
from pypower8.polycost import polycost
from pypower8.totcost import totcost
from pypower8.makeSdzip import makeSdzip
from pypower8._jacobian import YbusPattern
from pypower8._common import flow_lim, FLOW_LIM_P, FLOW_LIM_I, FLOW_LIM_P2


class Template:
    """Sparse matrix with a fixed structure filled from a value vector

    Entry `k` of the lists `rows`, `cols` takes `values[src[k]]` at fill
    time; entries with the same position are summed.
    """

    __slots__ = ("shape", "slot", "indices", "indptr", "nnz", "src", "fmt")

    def __init__(self, rows, cols, src, shape, fmt="csr"):
        rows = np.asarray(rows, dtype=np.int64)
        cols = np.asarray(cols, dtype=np.int64)
        if fmt == "csr":
            major, minor, nmajor = rows, cols, shape[0]
        else:
            major, minor, nmajor = cols, rows, shape[1]
        key = major * max(shape[0], shape[1], 1) + minor
        ukey, slot = np.unique(key, return_inverse=True)
        n = max(shape[0], shape[1], 1)
        umajor = ukey // n
        self.indices = (ukey % n).astype(np.int32)
        self.indptr = np.r_[0, np.cumsum(np.bincount(umajor, minlength=nmajor))].astype(np.int32)
        self.slot = slot
        self.nnz = len(ukey)
        self.src = np.asarray(src, dtype=np.int64)
        self.shape = shape
        self.fmt = fmt

    def fill(self, values):
        """Sparse matrix with the summed values"""
        data = np.bincount(self.slot, weights=values[self.src], minlength=self.nnz)
        cls = csr_matrix if self.fmt == "csr" else csc_matrix
        return cls((data, self.indices, self.indptr), self.shape)


class ACOPF:
    """Cost, constraints, and Hessian of the AC OPF for one problem

    The object is built once from the OPF model `om` (after `opf_setup`)
    and the options; `cost(x)`, `constraints(x)`, and `hessian(x, lmbda,
    cost_mult)` are the `f_fcn`, `gh_fcn`, and `hess_fcn` of `pips`.
    """

    def __init__(self, om, ppopt, Ybus, Yf, Yt):
        ppc = om.get_ppc()
        self.om = om
        baseMVA, bus, gen, branch, gencost = \
            ppc["baseMVA"], ppc["bus"], ppc["gen"], ppc["branch"], ppc["gencost"]
        self.baseMVA = baseMVA
        vv = om.get_idx()[0]
        nb, ng = bus.shape[0], gen.shape[0]
        self.nb, self.ng = nb, ng
        self.nx = om.getN('var')
        self.iVa = np.arange(vv["i1"]["Va"], vv["iN"]["Va"])
        self.iVm = np.arange(vv["i1"]["Vm"], vv["iN"]["Vm"])
        self.iPg = np.arange(vv["i1"]["Pg"], vv["iN"]["Pg"])
        self.iQg = np.arange(vv["i1"]["Qg"], vv["iN"]["Qg"])
        ny = om.getN('var', 'y')
        self.iy = np.arange(vv["i1"]["y"], vv["iN"]["y"]) if ny > 0 else np.zeros(0, int)
        self.flow_lim = flow_lim(ppopt)

        ## loads (ZIP model of MATPOWER 8.1, constant power by default)
        Sd = makeSdzip(baseMVA, bus, ppopt)
        self.Sdp, self.Sdi, self.Sdz = Sd['p'], Sd['i'], Sd['z']
        self.zip = bool(np.any(self.Sdi) or np.any(self.Sdz))
        self.gbus = gen[:, GEN_BUS].astype(np.intp)

        ## costs
        self.gencost = gencost
        self.ipol = np.flatnonzero(gencost[:, MODEL] == POLYNOMIAL)
        self.pcost = gencost[:ng, :]
        self.qcost = gencost[ng:2 * ng, :] if gencost.shape[0] > ng else None
        self.ipolp = np.flatnonzero(self.pcost[:, MODEL] == POLYNOMIAL)
        self.ipolq = np.flatnonzero(self.qcost[:, MODEL] == POLYNOMIAL) \
            if self.qcost is not None else np.zeros(0, int)
        cp = om.get_cost_params()
        self.N = cp["N"] if (issparse(cp["N"]) and cp["N"].nnz > 0) else None
        if self.N is not None:
            self.N = csr_matrix(self.N)
            self.Cw, self.H, self.dd, self.rh, self.kk, self.mm = \
                cp["Cw"], csr_matrix(cp["H"]), cp["dd"], cp["rh"], cp["kk"], cp["mm"]

        ## bus admittance pattern
        P = YbusPattern(Ybus)
        self.P = P
        nnz = len(P.rows)
        keys = P.rows.astype(np.int64) * nb + P.cols
        self.keys = keys
        self.tpos = np.searchsorted(keys, P.cols.astype(np.int64) * nb + P.rows)
        if not np.array_equal(keys[self.tpos], P.cols.astype(np.int64) * nb + P.rows):
            raise ValueError("ACOPF: Ybus is not structurally symmetric")

        ## constrained branches
        il = np.flatnonzero((branch[:, RATE_A] != 0) & (branch[:, RATE_A] < 1e10))
        self.il = il
        nl2 = len(il)
        self.nl2 = nl2
        f = branch[il, F_BUS].astype(np.intp)
        t = branch[il, T_BUS].astype(np.intp)
        self.f, self.t = f, t
        flow_max = branch[il, RATE_A] / baseMVA
        if self.flow_lim != FLOW_LIM_P:
            flow_max = flow_max**2  ## all but 'P' limit the square of the flow
        flow_max[flow_max == 0] = np.inf
        self.flow_max = flow_max
        Yf, Yt = csr_matrix(Yf), csr_matrix(Yt)
        def entry(Y, rows, cols):
            Y = Y[rows, :]
            return np.asarray(Y[np.arange(len(rows)), cols]).ravel() if len(rows) else np.zeros(0, complex)
        self.Yff = entry(Yf, il, f)
        self.Yft = entry(Yf, il, t)
        self.Ytf = entry(Yt, il, f)
        self.Ytt = entry(Yt, il, t)
        selfloop = f == t
        if np.any(selfloop):
            ## a branch from a bus to itself: put its admittance in one place
            self.Yft[selfloop] = 0
            self.Ytf[selfloop] = 0
        ## positions of (f,f), (f,t), (t,f), (t,t) in the Ybus pattern
        self.pff = np.searchsorted(keys, f.astype(np.int64) * nb + f)
        self.pft = np.searchsorted(keys, f.astype(np.int64) * nb + t)
        self.ptf = np.searchsorted(keys, t.astype(np.int64) * nb + f)
        self.ptt = np.searchsorted(keys, t.astype(np.int64) * nb + t)

        ## constraint Jacobian templates (constraints are rows; pips wants
        ## the transpose, which is free for CSR -> CSC)
        iVa, iVm, iPg, iQg = self.iVa, self.iVm, self.iPg, self.iQg
        r, c = P.rows, P.cols
        gr = np.r_[r, r, nb + r, nb + r, self.gbus, nb + self.gbus]
        gc = np.r_[iVa[c], iVm[c], iVa[c], iVm[c], iPg, iQg]
        gs = np.r_[np.arange(4 * nnz), 4 * nnz + np.arange(ng), 4 * nnz + np.arange(ng)]
        ## built as the transpose (nx x 2nb, CSC), the form pips uses
        self.dg_tpl = Template(gc, gr, gs, (self.nx, 2 * nb), fmt="csc")
        self.dg_const = -np.ones(ng)
        if nl2:
            k = np.arange(nl2)
            hr = np.r_[k, k, k, k, nl2 + k, nl2 + k, nl2 + k, nl2 + k]
            hc = np.r_[iVa[f], iVa[t], iVm[f], iVm[t], iVa[f], iVa[t], iVm[f], iVm[t]]
            self.dh_tpl = Template(hc, hr, np.arange(8 * nl2), (self.nx, 2 * nl2), fmt="csc")

        ## Hessian template: four bus blocks on the Ybus pattern, plus the
        ## diagonal cost terms on Pg and Qg
        hr = np.r_[iVa[r], iVa[r], iVm[r], iVm[r], iPg, iQg]
        hc = np.r_[iVa[c], iVm[c], iVa[c], iVm[c], iPg, iQg]
        self.H_tpl = Template(hr, hc, np.arange(4 * nnz + 2 * ng), (self.nx, self.nx), fmt="csc")

        self._cache_x = None
        self._cache = None

    # --- shared state -------------------------------------------------
    def _state(self, x):
        if self._cache_x is not None and np.array_equal(x, self._cache_x):
            return self._cache
        Va = x[self.iVa]
        Vm = x[self.iVm]
        V = Vm * np.exp(1j * Va)
        Ibus = self.P.Y @ V
        state = (V, Vm, Ibus)
        self._cache_x = x.copy()
        self._cache = state
        return state

    # --- cost ---------------------------------------------------------
    def _general_cost(self, x):
        N, H, Cw, dd, rh, kk, mm = self.N, self.H, self.Cw, self.dd, self.rh, self.kk, self.mm
        nw = N.shape[0]
        r = N @ x - rh                      ## Nx - rhat
        iLT = r < -kk                       ## below dead zone
        iEQ = (r == 0) & (kk == 0)          ## dead zone doesn't exist
        iGT = r > kk                        ## above dead zone
        iND = iLT | iEQ | iGT               ## rows that are Not in the Dead region
        kbar = np.where(iLT, kk, np.where(iGT, -kk, 0.0))
        rr = r + kbar                       ## apply non-dead zone shift
        m = np.where(iND, mm, 0.0)          ## dead zone or scale
        LLd = (dd == 1).astype(float)
        QQd = (dd == 2).astype(float)
        w = m * (LLd + QQd * rr) * rr
        HwC = H @ w + Cw
        AAd = m * (LLd + 2 * QQd * rr)      ## diagonal of M (LL + 2 QQ diag(rr))
        return w, HwC, AAd, QQd, m, nw

    def cost(self, x, return_hessian=False):
        """Generator and user defined costs, gradient (and Hessian)"""
        baseMVA, ng = self.baseMVA, self.ng
        nx = len(x)
        Pg = x[self.iPg]
        Qg = x[self.iQg]
        xx = np.concatenate([Pg, Qg]) * baseMVA
        ipol = self.ipol
        f = float(np.sum(totcost(self.gencost[ipol, :], xx[ipol]))) if len(ipol) else 0.0
        df = np.zeros(nx)
        if len(self.iy):
            f += x[self.iy].sum()
            df[self.iy] = 1
        df_dPgQg = np.zeros(2 * ng)
        if len(ipol):
            df_dPgQg[ipol] = baseMVA * polycost(self.gencost[ipol, :], xx[ipol], 1)
        df[self.iPg] += df_dPgQg[:ng]
        df[self.iQg] += df_dPgQg[ng:2 * ng]
        if self.N is not None:
            w, HwC, AAd, QQd, m, nw = self._general_cost(x)
            f += w @ (self.H @ w) / 2 + self.Cw @ w
            df += self.N.T @ (AAd * HwC)
        if not return_hessian:
            return f, df
        d2f = self.cost_hessian(x)
        return f, df, d2f

    def _cost_diag(self, x):
        baseMVA, ng = self.baseMVA, self.ng
        d2f_dPg2 = np.zeros(ng)
        d2f_dQg2 = np.zeros(ng)
        ip = self.ipolp
        if len(ip):
            d2f_dPg2[ip] = baseMVA**2 * polycost(self.pcost[ip, :], x[self.iPg][ip] * baseMVA, 2)
        iq = self.ipolq
        if len(iq):
            d2f_dQg2[iq] = baseMVA**2 * polycost(self.qcost[iq, :], x[self.iQg][iq] * baseMVA, 2)
        return d2f_dPg2, d2f_dQg2

    def _general_cost_hessian(self, x):
        w, HwC, AAd, QQd, m, nw = self._general_cost(x)
        NT = self.N.T.tocsr()
        AA = NT @ csr_matrix((AAd, (np.arange(nw), np.arange(nw))), (nw, nw))
        return AA @ self.H @ AA.T + \
            2 * NT @ csr_matrix((m * QQd * HwC, (np.arange(nw), np.arange(nw))), (nw, nw)) @ self.N

    def cost_hessian(self, x):
        """Hessian of the cost (sparse, nx x nx)"""
        nx = len(x)
        d2f_dPg2, d2f_dQg2 = self._cost_diag(x)
        i = np.r_[self.iPg, self.iQg]
        d2f = csr_matrix((np.r_[d2f_dPg2, d2f_dQg2], (i, i)), (nx, nx))
        if self.N is not None:
            d2f = d2f + self._general_cost_hessian(x)
        return d2f

    # --- constraints --------------------------------------------------
    def _flows(self, V):
        """Branch currents and powers at both ends of constrained branches"""
        Vf, Vt = V[self.f], V[self.t]
        If = self.Yff * Vf + self.Yft * Vt
        It = self.Ytf * Vf + self.Ytt * Vt
        return Vf, Vt, If, It

    def _flow_derivs(self, V, Vm):
        """Flow quantities F (complex) and their derivatives w.r.t.
        (Va_f, Va_t, Vm_f, Vm_t) at the from and to ends"""
        Vf, Vt, If, It = self._flows(V)
        nf, nt = Vf / Vm[self.f], Vt / Vm[self.t]
        if self.flow_lim == FLOW_LIM_I: ## current
            Ff, Ft = If, It
            dFf = (1j * self.Yff * Vf, 1j * self.Yft * Vt, self.Yff * nf, self.Yft * nt)
            dFt = (1j * self.Ytf * Vf, 1j * self.Ytt * Vt, self.Ytf * nf, self.Ytt * nt)
        else:                           ## power
            Ff = Vf * np.conj(If)
            Ft = Vt * np.conj(It)
            a = 1j * Vf * np.conj(self.Yft * Vt)
            b = 1j * Vt * np.conj(self.Ytf * Vf)
            dFf = (a, -a, nf * np.conj(If) + Vf * np.conj(self.Yff * nf), Vf * np.conj(self.Yft * nt))
            dFt = (-b, b, Vt * np.conj(self.Ytf * nf), nt * np.conj(It) + Vt * np.conj(self.Ytt * nt))
            if self.flow_lim in (FLOW_LIM_P, FLOW_LIM_P2):  ## real power
                Ff, Ft = Ff.real, Ft.real
                dFf = tuple(d.real for d in dFf)
                dFt = tuple(d.real for d in dFt)
        return Ff, Ft, dFf, dFt

    def constraints(self, x):
        """Nonlinear constraints and their gradients: h, g, dh, dg"""
        V, Vm, Ibus = self._state(x)
        baseMVA, nb = self.baseMVA, self.nb
        P = self.P

        ## power balance: g = V conj(Ybus V) - (Cg Sg - Sd(Vm))
        Sg = x[self.iPg] + 1j * x[self.iQg]
        Sbusg = np.bincount(self.gbus, weights=Sg.real, minlength=nb) + \
            1j * np.bincount(self.gbus, weights=Sg.imag, minlength=nb)
        if self.zip:
            Sd = self.Sdp + self.Sdi * Vm + self.Sdz * Vm**2
        else:
            Sd = self.Sdp
        mis = V * np.conj(Ibus) - Sbusg + Sd
        g = np.concatenate([mis.real, mis.imag])

        dVa, dVm = P.dS_dV_polar(V, Ibus)
        if self.zip:
            dVm[P.diag] += self.Sdi + 2 * Vm * self.Sdz
        dg = self.dg_tpl.fill(np.concatenate([dVa.real, dVm.real, dVa.imag, dVm.imag,
                                              self.dg_const]))

        ## branch flow limits
        if self.nl2:
            Ff, Ft, dFf, dFt = self._flow_derivs(V, Vm)
            if self.flow_lim == FLOW_LIM_P:     ## signed real power (MATPOWER 'P')
                h = np.concatenate([Ff - self.flow_max, Ft - self.flow_max])
                vals = np.concatenate(list(dFf) + list(dFt))
            elif self.flow_lim == FLOW_LIM_P2:  ## real power squared (MATPOWER '2')
                h = np.concatenate([Ff**2 - self.flow_max, Ft**2 - self.flow_max])
                vals = np.concatenate([2 * Ff * d for d in dFf] + [2 * Ft * d for d in dFt])
            else:
                h = np.concatenate([(Ff * np.conj(Ff)).real - self.flow_max,
                                    (Ft * np.conj(Ft)).real - self.flow_max])
                vals = np.concatenate([2 * (np.conj(Ff) * d).real for d in dFf] +
                                      [2 * (np.conj(Ft) * d).real for d in dFt])
            dh = self.dh_tpl.fill(vals)
        else:
            h = np.zeros(0)
            dh = None
        return h, g, dh, dg

    # --- Hessian ------------------------------------------------------
    def _bus_hessian(self, V, Vm, Ibus, lam):
        """Re of d2Sbus_dV2 blocks (aa, av, va, vv) on the Ybus pattern for
        complex multipliers lam (MATPOWER `d2Sbus_dV2`)"""
        P = self.P
        r, c, y, diag, tpos = P.rows, P.cols, P.Y.data, P.diag, self.tpos
        nnz = len(r)
        C = lam[r] * V[r] * np.conj(y * V[c])       ## C = diag(lam V) conj(Ybus diag(V))
        Ed = -np.conj(V) * (np.conj(P.Y.T) @ (V * lam))  ## diagonal of E
        Fd = -lam * V * np.conj(Ibus)               ## diagonal of F - C
        ## E = C.T (off-diagonal part) + diag(Ed); F = C + diag(Fd)
        Gaa = C + C[tpos]
        Gaa[diag] += Ed + Fd
        EmF = C[tpos] - C
        EmF[diag] += Ed - Fd
        Gva = 1j * EmF / Vm[r]
        Gav = Gva[tpos]
        Gvv = (C + C[tpos]) / (Vm[r] * Vm[c])
        return Gaa.real, Gav.real, Gva.real, Gvv.real

    def _branch_hessian(self, V, Vm, muF, muT, out):
        """Add the Hessian of the branch flow limits to `out` (aa, av, va,
        vv arrays on the Ybus pattern)"""
        f, t = self.f, self.t
        Ff, Ft, dFf, dFt = self._flow_derivs(V, Vm)
        aa, av, va, vv = out
        pos = (self.pff, self.pft, self.ptf, self.ptt)
        nnz = len(aa)

        def acc(arr, idx, vals):
            arr += np.bincount(idx, weights=vals, minlength=nnz)

        ## first-derivative products 2 Re(dF' diag(mu) conj(dF)), per branch;
        ## none for the linear 'P' limit
        for mu, d in (() if self.flow_lim == FLOW_LIM_P else ((muF, dFf), (muT, dFt))):
            daf, dat, dvf, dvt = d
            da = (daf, dat)
            dv = (dvf, dvt)
            for (j, k), p in zip(((0, 0), (0, 1), (1, 0), (1, 1)), pos):
                acc(aa, p, 2 * (mu * da[j] * np.conj(da[k])).real)
                acc(va, p, 2 * (mu * dv[j] * np.conj(da[k])).real)
                acc(av, p, 2 * (mu * da[j] * np.conj(dv[k])).real)
                acc(vv, p, 2 * (mu * dv[j] * np.conj(dv[k])).real)

        if self.flow_lim == FLOW_LIM_I:
            ## current: d2Ibr_dV2 is diagonal
            for mu, F, Yo, Yx in ((muF, Ff, self.Yff, self.Yft), (muT, Ft, self.Ytf, self.Ytt)):
                lam = np.conj(F) * mu
                ## (Ybr.' * lam) at f and t
                yl = np.bincount(f, weights=(Yo * lam).real, minlength=self.nb) + \
                    1j * np.bincount(f, weights=(Yo * lam).imag, minlength=self.nb) + \
                    np.bincount(t, weights=(Yx * lam).real, minlength=self.nb) + \
                    1j * np.bincount(t, weights=(Yx * lam).imag, minlength=self.nb)
                Haa = -yl * V
                Hva = -1j * Haa / Vm
                diag = self.P.diag
                aa[diag] += 2 * Haa.real
                va[diag] += 2 * Hva.real
                av[diag] += 2 * Hva.real
            return

        ## power: second derivative term 2 Re(d2Sbr_dV2(Cbr, Ybr, V, mu conj(Sbr))),
        ## or Re(d2Sbr_dV2(Cbr, Ybr, V, mu)) for the linear 'P' limit (the
        ## terms below carry the factor 2, so lam = mu / 2 there)
        nb = self.nb
        for mu, F, own, Yo, Yx in ((muF, Ff, f, self.Yff, self.Yft), (muT, Ft, t, self.Ytf, self.Ytt)):
            lam = mu / 2 if self.flow_lim == FLOW_LIM_P else mu * np.conj(F)
            ## A = Ybr' diag(lam) Cbr: entries (f, own) and (t, own)
            j = np.concatenate([f, t])
            k = np.concatenate([own, own])
            a = np.concatenate([np.conj(Yo) * lam, np.conj(Yx) * lam])
            p = np.searchsorted(self.keys, j.astype(np.int64) * nb + k)
            pt = self.tpos[p]
            Bv = np.conj(V[j]) * a * V[k]                   ## B = conj(diag V) A diag V
            D = np.conj(V) * (np.bincount(j, weights=(a * V[k]).real, minlength=nb) +
                              1j * np.bincount(j, weights=(a * V[k]).imag, minlength=nb))
            E = V * (np.bincount(k, weights=(a * np.conj(V[j])).real, minlength=nb) +
                     1j * np.bincount(k, weights=(a * np.conj(V[j])).imag, minlength=nb))
            ## B + B.T at p (j,k) and pt (k,j)
            diag = self.P.diag
            # Haa = B + B.T - D - E
            acc(aa, p, 2 * Bv.real)
            acc(aa, pt, 2 * Bv.real)
            aa[diag] += 2 * (-D - E).real
            # Hva = 1j G (B - B.T - D + E), G = diag(1/Vm) on rows
            rp = j; rpt = k
            acc(va, p, 2 * (1j * Bv / Vm[rp]).real)
            acc(va, pt, 2 * (-1j * Bv / Vm[rpt]).real)
            va[diag] += 2 * (1j * (-D + E) / Vm).real
            # Hav = Hva.T
            acc(av, pt, 2 * (1j * Bv / Vm[rp]).real)
            acc(av, p, 2 * (-1j * Bv / Vm[rpt]).real)
            av[diag] += 2 * (1j * (-D + E) / Vm).real
            # Hvv = G (B + B.T) G
            s = 2 * (Bv / (Vm[j] * Vm[k])).real
            acc(vv, p, s)
            acc(vv, pt, s)

    def hessian(self, x, lmbda, cost_mult=1.0):
        """Hessian of the Lagrangian (CSC, nx x nx)"""
        V, Vm, Ibus = self._state(x)
        nb = self.nb
        lam = np.asarray(lmbda["eqnonlin"])
        lamP, lamQ = lam[:nb], lam[nb:2 * nb]
        aa, av, va, vv = self._bus_hessian(V, Vm, Ibus, lamP - 1j * lamQ)
        aa, av, va, vv = aa.copy(), av.copy(), va.copy(), vv.copy()
        if self.zip:
            ## second derivative of the load with respect to Vm
            vv[self.P.diag] += 2 * (lamP * self.Sdz.real + lamQ * self.Sdz.imag)
        if self.nl2:
            mu = np.asarray(lmbda["ineqnonlin"])
            self._branch_hessian(V, Vm, mu[:self.nl2], mu[self.nl2:2 * self.nl2],
                                 (aa, av, va, vv))
        d2f_dPg2, d2f_dQg2 = self._cost_diag(x)
        Lxx = self.H_tpl.fill(np.concatenate([aa, av, va, vv,
                                              cost_mult * d2f_dPg2, cost_mult * d2f_dQg2]))
        if self.N is not None:
            Lxx = Lxx + cost_mult * self._general_cost_hessian(x)
        return Lxx
