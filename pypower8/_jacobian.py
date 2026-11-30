# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""@private Sparse derivative kernels that work on the pattern of `Ybus`

The PYPOWER 5 derivative functions form each derivative from products of
sparse diagonal matrices, and `newtonpf` then cuts four blocks out of them
and stacks them. Here the derivatives are computed directly on the stored
elements of `Ybus`, and the Newton Jacobian is filled by one gather into a
CSC matrix whose structure is computed once per solve.
"""

import numpy as np
from scipy.sparse import coo_matrix, csc_matrix, csr_matrix

from pypower8._common import to_csr


class YbusPattern:
    """Stored elements of `Ybus` (CSR, sorted, every diagonal element stored)"""

    __slots__ = ("Y", "n", "rows", "cols", "diag")

    def __init__(self, Ybus):
        Y = to_csr(Ybus)
        n = Y.shape[0]
        rows = np.repeat(np.arange(n), np.diff(Y.indptr))
        cols = Y.indices
        diag = np.full(n, -1, dtype=np.intp)
        isdiag = rows == cols
        diag[rows[isdiag]] = np.flatnonzero(isdiag)
        missing = np.flatnonzero(diag < 0)
        if len(missing):
            ## store explicit zeros on the diagonal
            Y = coo_matrix((np.r_[Y.data, np.zeros(len(missing), dtype=Y.dtype)],
                            (np.r_[rows, missing], np.r_[cols, missing])),
                           Y.shape).tocsr()
            Y.sum_duplicates()
            rows = np.repeat(np.arange(n), np.diff(Y.indptr))
            cols = Y.indices
            isdiag = rows == cols
            diag[rows[isdiag]] = np.flatnonzero(isdiag)
        self.Y, self.n, self.rows, self.cols, self.diag = Y, n, rows, cols, diag

    def dS_dV_polar(self, V, Ibus=None):
        """Values of dSbus/dVa and dSbus/dVm on the pattern"""
        Y, rows, cols, diag = self.Y, self.rows, self.cols, self.diag
        if Ibus is None:
            Ibus = Y @ V
        Vm = np.abs(V)
        Vnorm = V / Vm
        Vr = V[rows]
        dVa = -1j * Vr * np.conj(Y.data * V[cols])
        dVa[diag] += 1j * V * np.conj(Ibus)
        dVm = Vr * np.conj(Y.data * Vnorm[cols])
        dVm[diag] += np.conj(Ibus) * Vnorm
        return dVa, dVm

    def dS_dV_cart(self, V, Ibus=None):
        """Values of dSbus/dVr and dSbus/dVi on the pattern"""
        Y, rows, diag = self.Y, self.rows, self.diag
        if Ibus is None:
            Ibus = Y @ V
        VYc = V[rows] * np.conj(Y.data)
        dVr = VYc.copy()
        dVr[diag] += np.conj(Ibus)
        dVi = -1j * VYc
        dVi[diag] += 1j * np.conj(Ibus)
        return dVr, dVi

    def matrix(self, values):
        """CSR matrix with the pattern of `Ybus` and the given values"""
        Y = self.Y
        return csr_matrix((values, Y.indices, Y.indptr), Y.shape)


class BlockJacobian:
    """Jacobian assembled from blocks of matrices that share the `Ybus`
    pattern

    `blocks` is a list of `(part, rowbuses, colbuses, roff, coff)` where
    `part` indexes the stacked value arrays passed to `fill()`, and the
    block puts element `(i, k)` of that part at Jacobian row
    `roff + position of i in rowbuses` and column
    `coff + position of k in colbuses`. `extra` adds entries that do not
    follow the pattern (given as rows, cols, and their own values at fill
    time).
    """

    __slots__ = ("shape", "indices", "indptr", "gather", "nvals", "nextra", "order")

    def __init__(self, pattern, blocks, nrows, ncols, extra=None):
        n = pattern.n
        rows, cols = pattern.rows, pattern.cols
        nnz = len(rows)
        jr, jc, src = [], [], []
        for part, rbus, cbus, roff, coff in blocks:
            rmap = np.full(n, -1, dtype=np.intp)
            rmap[rbus] = np.arange(len(rbus))
            cmap = np.full(n, -1, dtype=np.intp)
            cmap[cbus] = np.arange(len(cbus))
            r, c = rmap[rows], cmap[cols]
            k = np.flatnonzero((r >= 0) & (c >= 0))
            jr.append(r[k] + roff)
            jc.append(c[k] + coff)
            src.append(k + part * nnz)
        if extra is not None:
            er, ec = extra
            base = max([b[0] for b in blocks] + [-1]) + 1
            jr.append(np.asarray(er, dtype=np.intp))
            jc.append(np.asarray(ec, dtype=np.intp))
            ## extra values follow the stacked parts
            src.append(base * nnz + np.arange(len(er)))
            self.nextra = len(er)
        else:
            self.nextra = 0
        jr = np.concatenate(jr) if jr else np.zeros(0, np.intp)
        jc = np.concatenate(jc) if jc else np.zeros(0, np.intp)
        src = np.concatenate(src) if src else np.zeros(0, np.intp)
        order = np.lexsort((jr, jc))
        self.indices = jr[order].astype(np.int32)
        self.indptr = np.r_[0, np.cumsum(np.bincount(jc, minlength=ncols))].astype(np.int32)
        self.gather = src[order]
        self.shape = (nrows, ncols)
        self.nvals = nnz
        self.order = order

    def fill(self, stacked):
        """CSC Jacobian from the stacked real values"""
        return csc_matrix((stacked[self.gather], self.indices, self.indptr),
                          self.shape)
