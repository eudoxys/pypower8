# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Python Interior Point Solver (PIPS), a port of MIPS 1.5 (MATPOWER 8.1).
"""

import numpy as np
from numpy.linalg import norm
from scipy.sparse import issparse, csr_matrix, csc_matrix, eye, vstack, hstack, diags

from pypower8.pipsver import pipsver
from pypower8._common import linsolve


EPS = np.finfo(float).eps


def _sparse(A, shape):
    """Return A as CSR, or an empty CSR matrix of the given shape"""
    if A is None:
        return csr_matrix(shape)
    if not issparse(A):
        A = csr_matrix(np.atleast_2d(A))
    return A.tocsr()


def _compressed(A, shape, fmt="csr"):
    """Return A as a CSR or CSC matrix without converting one that already
    is (an empty matrix of format `fmt` if A is None)"""
    if A is None:
        return csc_matrix(shape) if fmt == "csc" else csr_matrix(shape)
    if not issparse(A):
        A = csr_matrix(np.atleast_2d(A))
    if A.format in ("csr", "csc"):
        return A
    return A.asformat(fmt)


class _Columns:
    """Two sparse matrices side by side, [A B], without stacking them

    The derivatives of the constraints are the nonlinear part (new at each
    iterate) next to the constant linear part; products are formed from
    the parts.
    """

    __slots__ = ("A", "B", "BT", "na", "shape")

    def __init__(self, A, B, BT=None):
        self.A, self.B = A, B
        self.BT = B.T if BT is None else BT  ## B.T, kept for rmatvec
        self.na = A.shape[1]
        self.shape = (A.shape[0], A.shape[1] + B.shape[1])

    def __matmul__(self, v):
        """[A B] v"""
        out = self.A @ v[:self.na]
        if self.B.shape[1]:
            out = out + self.B @ v[self.na:]
        return out

    def rmatvec(self, v):
        """[A B].T v"""
        if self.B.shape[1]:
            return np.concatenate([self.A.T @ v, self.BT @ v])
        return self.A.T @ v

    def gram(self, w):
        """[A B] diag(w) [A B].T"""
        na = self.na
        out = (self.A @ diags(w[:na]) @ self.A.T) if na else None
        if self.B.shape[1]:
            BB = self.B @ diags(w[na:]) @ self.B.T
            out = BB if out is None else out + BB
        return out

    def tocsr(self):
        """[A B] as one CSR matrix"""
        if self.B.shape[1] == 0:
            return self.A.tocsr()
        if self.na == 0:
            return self.B.tocsr()
        return hstack([self.A, self.B], "csr")


def _kkt(M, dg):
    """[[M, dg], [dg.T, 0]] as CSC, assembled from COO arrays"""
    nx = M.shape[0]
    neq = dg.shape[1]
    M = M.tocoo()
    D = dg.tocoo()
    rows = np.concatenate([M.row, D.row, D.col + nx])
    cols = np.concatenate([M.col, D.col + nx, D.row])
    data = np.concatenate([M.data, D.data, D.data])
    from scipy.sparse import coo_matrix # pylint: disable=import-outside-toplevel
    return coo_matrix((data, (rows, cols)), (nx + neq, nx + neq)).tocsc()


def _major_pairs(D):
    """All ordered pairs of stored entries that share a major index (a
    constraint) in the compressed matrix `D` (CSC with one column per
    constraint, or CSR with one row per constraint).

    Returns `(major, ia, ib)`: the constraint of each pair and the positions
    of its two entries in `D.data`.
    """
    cnt = np.diff(D.indptr)
    major = np.repeat(np.arange(len(cnt)), cnt)        ## constraint of each entry
    reps = cnt[major]                                   ## pairs that start at each entry
    ia = np.repeat(np.arange(len(major)), reps)
    first = np.cumsum(reps) - reps
    ib = np.repeat(D.indptr[major], reps) + np.arange(len(ia)) - np.repeat(first, reps)
    return major[ia], ia, ib


def _same_pattern(A, B):
    return A.shape == B.shape and A.format == B.format and \
        np.array_equal(A.indptr, B.indptr) and np.array_equal(A.indices, B.indices)


class _KKTPattern:
    """KKT matrix [[M, dg], [dg.T, 0]] with M = Lxx + dhn diag(wn) dhn.T +
    Ai.T diag(wl) Ai, on a sparsity pattern computed once

    `Lxx` is CSR or CSC, `dhn` and `dgn` are CSC with one column per
    nonlinear constraint, and `Ai` and `Ae` are the CSR linear constraint
    matrices (one row per constraint). The pattern is the union of the
    patterns of all terms, with explicit zeros kept, so it does not change
    between iterations; `fill()` computes the values with one `bincount`.
    `matches()` tells whether new `Lxx`, `dhn` and `dgn` have the patterns
    the object was built for.
    """

    def __init__(self, Lxx, dhn, Ai, dgn, Ae):
        nx = Lxx.shape[0]
        ngn, ne = dgn.shape[1], Ae.shape[0]
        n = nx + ngn + ne
        self.Lxx, self.dhn, self.dgn = Lxx, dhn, dgn
        L = Lxx.tocoo()
        hk, ha, hb = _major_pairs(dhn)
        lk, la, lb = _major_pairs(Ai)
        gc = np.repeat(np.arange(ngn), np.diff(dgn.indptr))
        E = Ae.tocoo()
        rows = [L.row, dhn.indices[ha], Ai.indices[la],
                dgn.indices, gc + nx, E.col, E.row + nx + ngn]
        cols = [L.col, dhn.indices[hb], Ai.indices[lb],
                gc + nx, dgn.indices, E.row + nx + ngn, E.col]
        sizes = np.cumsum([0] + [len(r) for r in rows])
        key = np.concatenate(cols).astype(np.int64) * n + np.concatenate(rows)
        ukey, slot = np.unique(key, return_inverse=True)
        self.nnz = len(ukey)
        self.indices = (ukey % n).astype(np.int32)
        self.indptr = np.r_[0, np.cumsum(np.bincount(ukey // n, minlength=n))].astype(np.int32)
        self.shape = (n, n)
        part = [slot[sizes[k]:sizes[k + 1]] for k in range(len(rows))]
        self.sL, self.sH, self.sA = part[0], part[1], part[2]
        self.sG = np.concatenate([part[3], part[4]])
        self.hk, self.ha, self.hb = hk, ha, hb
        self.lk, self.lprod = lk, Ai.data[la] * Ai.data[lb]
        ## the linear equality part is constant
        self.base = np.bincount(np.concatenate([part[5], part[6]]),
                                weights=np.concatenate([E.data, E.data]), minlength=self.nnz)

    def matches(self, Lxx, dhn, dgn):
        """Whether the arguments have the patterns of this object"""
        return _same_pattern(Lxx, self.Lxx) and _same_pattern(dhn, self.dhn) \
            and _same_pattern(dgn, self.dgn)

    def fill(self, Lxx, dhn, wn, wl, dgn):
        """KKT matrix (CSC) for the given values and inequality weights"""
        nnz = self.nnz
        d = dhn.data
        v = self.base + np.bincount(self.sL, weights=Lxx.data, minlength=nnz)
        if len(self.hk):
            v += np.bincount(self.sH, weights=wn[self.hk] * d[self.ha] * d[self.hb], minlength=nnz)
        if len(self.lk):
            v += np.bincount(self.sA, weights=wl[self.lk] * self.lprod, minlength=nnz)
        if dgn.nnz:
            v += np.bincount(self.sG, weights=np.concatenate([dgn.data, dgn.data]), minlength=nnz)
        return csc_matrix((v, self.indices, self.indptr), self.shape)


def _ninf(x):
    return norm(x, np.inf) if len(x) else 0.0


def pips(f_fcn, x0=None, A=None, l=None, u=None, xmin=None, xmax=None,
         gh_fcn=None, hess_fcn=None, opt=None):
    """Primal-dual interior point method for NLP (nonlinear programming).
    Minimize a function F(X) beginning from a starting point M{x0}, subject to
    optional linear and nonlinear constraints and variable bounds::

            min f(x)
             x

    subject to::

            g(x) = 0            (nonlinear equalities)
            h(x) <= 0           (nonlinear inequalities)
            l <= A*x <= u       (linear constraints)
            xmin <= x <= xmax   (variable bounds)

    Note: The calling syntax is almost identical to that of FMINCON from
    MathWorks' Optimization Toolbox. The main difference is that the linear
    constraints are specified with C{A}, C{L}, C{U} instead of C{A}, C{B},
    C{Aeq}, C{Beq}. The functions for evaluating the objective function,
    constraints and Hessian are identical.

    Example from U{http://en.wikipedia.org/wiki/Nonlinear_programming}:
        >>> from numpy import array, r_, float64, dot
        >>> from scipy.sparse import csr_matrix
        >>> def f2(x):
        ...     f = -x[0] * x[1] - x[1] * x[2]
        ...     df = -r_[x[1], x[0] + x[2], x[1]]
        ...     # actually not used since 'hess_fcn' is provided
        ...     d2f = -array([[0, 1, 0], [1, 0, 1], [0, 1, 0]], float64)
        ...     return f, df, d2f
        >>> def gh2(x):
        ...     h = dot(array([[1, -1, 1],
        ...                    [1,  1, 1]]), x**2) + array([-2.0, -10.0])
        ...     dh = 2 * csr_matrix(array([[ x[0], x[0]],
        ...                                [-x[1], x[1]],
        ...                                [ x[2], x[2]]]))
        ...     g = array([])
        ...     dg = None
        ...     return h, g, dh, dg
        >>> def hess2(x, lam, cost_mult=1):
        ...     mu = lam["ineqnonlin"]
        ...     a = r_[dot(2 * array([1, 1]), mu), -1, 0]
        ...     b = r_[-1, dot(2 * array([-1, 1]), mu),-1]
        ...     c = r_[0, -1, dot(2 * array([1, 1]), mu)]
        ...     Lxx = csr_matrix(array([a, b, c]))
        ...     return Lxx
        >>> x0 = array([1, 1, 0], float64)
        >>> solution = pips(f2, x0, gh_fcn=gh2, hess_fcn=hess2)
        >>> round(solution["f"], 11) == -7.07106725919
        True
        >>> solution["output"]["iterations"]
        8

    Ported by Richard Lincoln from the MATLAB Interior Point Solver (MIPS)
    (v1.9) by Ray Zimmerman.  MIPS is distributed as part of the MATPOWER
    project, developed at the Power System Engineering Research Center (PSERC) (PSERC),
    Cornell. See U{http://www.pserc.cornell.edu/matpower/} for more info.
    MIPS was ported by Ray Zimmerman from C code written by H. Wang for his
    PhD dissertation:
      - "On the Computation and Application of Multi-period
        Security-Constrained Optimal Power Flow for Real-time
        Electricity Market Operations", Cornell University, May 2007.

    See also:
      - H. Wang, C. E. Murillo-Sanchez, R. D. Zimmerman, R. J. Thomas,
        "On Computational Issues of Market-Based Optimal Power Flow",
        IEEE Transactions on Power Systems, Vol. 22, No. 3, Aug. 2007,
        pp. 1185-1193.

    All parameters are optional except C{f_fcn} and C{x0}.
    @param f_fcn: Function that evaluates the objective function, its gradients
                  and Hessian for a given value of M{x}. If there are
                  nonlinear constraints, the Hessian information is provided
                  by the 'hess_fcn' argument and is not required here.
    @type f_fcn: callable
    @param x0: Starting value of optimization vector M{x}.
    @type x0: array
    @param A: Optional linear constraints.
    @type A: csr_matrix
    @param l: Optional linear constraints. Default values are M{-inf}.
    @type l: array
    @param u: Optional linear constraints. Default values are M{inf}.
    @type u: array
    @param xmin: Optional lower bounds on the M{x} variables, defaults are
                 M{-inf}.
    @type xmin: array
    @param xmax: Optional upper bounds on the M{x} variables, defaults are
                 M{inf}.
    @type xmax: array
    @param gh_fcn: Function that evaluates the optional nonlinear constraints
                   and their gradients for a given value of M{x}.
    @type gh_fcn: callable
    @param hess_fcn: Handle to function that computes the Hessian of the
                     Lagrangian for given values of M{x}, M{lambda} and M{mu},
                     where M{lambda} and M{mu} are the multipliers on the
                     equality and inequality constraints, M{g} and M{h},
                     respectively.
    @type hess_fcn: callable
    @param opt: optional options dictionary with the following keys, all of
                which are also optional (default values shown in parentheses)
                  - C{verbose} (False) - Controls level of progress output
                    displayed
                  - C{feastol} (1e-6) - termination tolerance for feasibility
                    condition
                  - C{gradtol} (1e-6) - termination tolerance for gradient
                    condition
                  - C{comptol} (1e-6) - termination tolerance for
                    complementarity condition
                  - C{costtol} (1e-6) - termination tolerance for cost
                    condition
                  - C{max_it} (150) - maximum number of iterations
                  - C{step_control} (False) - set to True to enable step-size
                    control
                  - C{max_red} (20) - maximum number of step-size reductions if
                    step-control is on
                  - C{cost_mult} (1.0) - cost multiplier used to scale the
                    objective function for improved conditioning. Note: This
                    value is also passed as the 3rd argument to the Hessian
                    evaluation function so that it can appropriately scale the
                    objective function term in the Hessian of the Lagrangian.
    @type opt: dict

    @rtype: dict
    @return: The solution dictionary has the following keys:
               - C{x} - solution vector
               - C{f} - final objective function value
               - C{eflag} - exit status
                   - 1 = first order optimality conditions satisfied
                   - 0 = maximum number of iterations reached
                   - -1 = numerically failed
               - C{output} - output dictionary with keys:
                   - C{iterations} - number of iterations performed
                   - C{hist} - list of arrays with trajectories of the
                     following: feascond, gradcond, compcond, costcond, gamma,
                     stepsize, obj, alphap, alphad
                   - C{message} - exit message
               - C{lmbda} - dictionary containing the Langrange and Kuhn-Tucker
                 multipliers on the constraints, with keys:
                   - C{eqnonlin} - nonlinear equality constraints
                   - C{ineqnonlin} - nonlinear inequality constraints
                   - C{mu_l} - lower (left-hand) limit on linear constraints
                   - C{mu_u} - upper (right-hand) limit on linear constraints
                   - C{lower} - lower bound on optimization variables
                   - C{upper} - upper bound on optimization variables

    This is a port of MIPS 1.5 (MATPOWER 8.1). Differences from the PIPS
    of PYPOWER 5.1.16:

      - C{eflag} is -1 when the method fails numerically (PIPS returns
        C{False}, the same as not converging);
      - a Newton step longer than C{opt["max_stepsize"]} (default 1e10)
        is a numerical failure (MIPS 1.3), so a nearly singular KKT system
        ends the solve instead of producing C{nan} iterates;
      - the algorithm constants (C{xi}, C{sigma}, C{z0}, C{alpha_min},
        C{rho_min}, C{rho_max}, C{mu_threshold}, C{max_stepsize}) are
        options, with the MIPS 1.5 defaults; options given as 0 or
        C{None} get their defaults, as in MIPS;
      - C{opt["linsolver"]} selects the linear solver (see C{linsolve} in
        C{pypower8._common}); the default factors the KKT matrix with
        SuperLU using a minimum degree ordering of A'+A.

    @see: U{https://github.com/MATPOWER/mips}

    @author: Ray Zimmerman (PSERC Cornell)
    """
    if isinstance(f_fcn, dict):  ## problem dict
        p = f_fcn
        f_fcn = p['f_fcn']
        x0 = p['x0']
        A = p.get('A', A)
        l = p.get('l', l)
        u = p.get('u', u)
        xmin = p.get('xmin', xmin)
        xmax = p.get('xmax', xmax)
        gh_fcn = p.get('gh_fcn', gh_fcn)
        hess_fcn = p.get('hess_fcn', hess_fcn)
        opt = p.get('opt', opt)
    if x0 is None:
        raise ValueError("pips: x0 is required")
    x0 = np.asarray(x0, dtype=float).ravel()
    nx = x0.shape[0]                    # number of optimization variables

    # linear constraints, by default none
    A = None if A is None else _sparse(A, (0, nx))
    if A is None or A.shape[0] == 0 or (
            (l is None or np.all(np.asarray(l) == -np.inf)) and
            (u is None or np.all(np.asarray(u) == np.inf))):
        A = csr_matrix((0, nx))
    nA = A.shape[0]
    u = np.full(nA, np.inf) if u is None or len(np.atleast_1d(u)) == 0 else np.asarray(u, dtype=float).ravel()
    l = np.full(nA, -np.inf) if l is None or len(np.atleast_1d(l)) == 0 else np.asarray(l, dtype=float).ravel()
    if len(u) != nA:
        u = np.full(nA, np.inf)
    if len(l) != nA:
        l = np.full(nA, -np.inf)
    xmin = np.full(nx, -np.inf) if xmin is None or len(np.atleast_1d(xmin)) == 0 else np.asarray(xmin, dtype=float).ravel()
    xmax = np.full(nx, np.inf) if xmax is None or len(np.atleast_1d(xmax)) == 0 else np.asarray(xmax, dtype=float).ravel()

    nonlinear = gh_fcn is not None

    # options (MIPS 1.5 defaults; 0 or None means default)
    opt = {} if opt is None else dict(opt)
    def option(name, default, zero_is_default=False):
        value = opt.get(name)
        if value is None or (zero_is_default and value == 0):
            value = default
        opt[name] = value
        return value
    feastol = option("feastol", 1e-6, True)
    gradtol = option("gradtol", 1e-6, True)
    comptol = option("comptol", 1e-6, True)
    costtol = option("costtol", 1e-6, True)
    max_it = option("max_it", 150)
    max_red = opt.get("max_red", (opt.get("sc") or {}).get("red_it", 20)) or 20
    step_control = bool(option("step_control", False))
    cost_mult = option("cost_mult", 1)
    verbose = option("verbose", 0)
    xi = option("xi", 0.99995)
    sigma = option("sigma", 0.1)
    z0 = option("z0", 1)
    alpha_min = option("alpha_min", 1e-8)
    rho_min = option("rho_min", 0.95)
    rho_max = option("rho_max", 1.05)
    mu_threshold = option("mu_threshold", 1e-5)
    max_stepsize = option("max_stepsize", 1e10)
    linsolver = option("linsolver", "")
    if xi >= 1 or xi < 0.5:
        raise ValueError("pips: opt['xi'] (%g) must be a number slightly less than 1" % xi)
    if sigma > 1 or sigma <= 0:
        raise ValueError("pips: opt['sigma'] (%g) must be a number between 0 and 1" % sigma)

    # initialize history
    hist = []

    # initialize
    i = 0                       # iteration counter
    converged = False           # flag
    eflag = 0                   # exit flag

    # add var limits to linear constraints
    AA = vstack([eye(nx, nx, format="csr"), A], "csr")
    ll = np.r_[xmin, l]
    uu = np.r_[xmax, u]

    # split up linear constraints
    ieq = np.flatnonzero(np.abs(uu - ll) <= EPS)
    igt = np.flatnonzero((uu >= 1e10) & (ll > -1e10))
    ilt = np.flatnonzero((ll <= -1e10) & (uu < 1e10))
    ibx = np.flatnonzero((np.abs(uu - ll) > EPS) & (uu < 1e10) & (ll > -1e10))
    Ae = AA[ieq, :]
    be = uu[ieq]
    Ai = vstack([AA[ilt, :], -AA[igt, :], AA[ibx, :], -AA[ibx, :]], "csr")
    bi = np.r_[uu[ilt], -ll[igt], uu[ibx], -ll[ibx]]
    AeT = Ae.T.tocsr()
    AiT = Ai.T.tocsr()

    def evaluate(x):
        """cost, constraints, and their first derivatives at x"""
        f, df = f_fcn(x)
        f = f * cost_mult
        df = np.asarray(df, dtype=float).ravel() * cost_mult
        if nonlinear:
            hn, gn, dhn, dgn = gh_fcn(x)
            hn = np.asarray(hn, dtype=float).ravel()
            gn = np.asarray(gn, dtype=float).ravel()
            ## CSC: one column per constraint, as the KKT pattern expects
            dhn = _compressed(dhn, (nx, len(hn)), "csc").tocsc()
            dgn = _compressed(dgn, (nx, len(gn)), "csc").tocsc()
            h = np.concatenate([hn, Ai @ x - bi])
            g = np.concatenate([gn, Ae @ x - be])
            dh = _Columns(dhn, AiT, Ai)
            dg = _Columns(dgn, AeT, Ae)
        else:
            hn = gn = np.zeros(0)
            h = Ai @ x - bi
            g = Ae @ x - be
            dh = _Columns(csc_matrix((nx, 0)), AiT, Ai)
            dg = _Columns(csc_matrix((nx, 0)), AeT, Ae)
        return f, df, h, g, dh, dg, len(hn), len(gn)

    def constraints(x):
        """cost and constraints at x (no derivatives)"""
        f = f_fcn(x)[0] * cost_mult
        if nonlinear:
            hn, gn = gh_fcn(x)[:2]
            h = np.concatenate([np.asarray(hn, dtype=float).ravel(), Ai @ x - bi])
            g = np.concatenate([np.asarray(gn, dtype=float).ravel(), Ae @ x - be])
        else:
            h = Ai @ x - bi
            g = Ae @ x - be
        return f, h, g

    # evaluate cost f(x0) and constraints g(x0), h(x0)
    kkt_pattern = None
    kkt_rebuilds = 0
    x = x0.copy()
    f, df, h, g, dh, dg, niqnln, neqnln = evaluate(x)

    # grab some dimensions
    neq = g.shape[0]            # number of equality constraints
    niq = h.shape[0]            # number of inequality constraints
    nlt = len(ilt)              # number of upper bounded linear inequalities
    ngt = len(igt)              # number of lower bounded linear inequalities
    nbx = len(ibx)              # number of doubly bounded linear inequalities

    # initialize gamma, lam, mu, z, e
    gamma = 1.0                 # barrier coefficient
    lam = np.zeros(neq)
    z = z0 * np.ones(niq)
    mu = z.copy()
    k = h < -z0
    z[k] = -h[k]
    k = (gamma / z) > z0        # (seems k is always empty if gamma = z0 = 1)
    mu[k] = gamma / z[k]
    e = np.ones(niq)

    # check tolerance
    f0 = f
    if step_control:
        L = f + lam @ g + mu @ (h + z) - gamma * np.sum(np.log(z))

    Lx = df + dg @ lam + dh @ mu
    maxh = np.max(h) if len(h) else 0.0
    feascond = max(_ninf(g), maxh) / (1 + max(_ninf(x), _ninf(z)))
    gradcond = _ninf(Lx) / (1 + max(_ninf(lam), _ninf(mu)))
    compcond = (z @ mu) / (1 + _ninf(x))
    costcond = abs(f - f0) / (1 + abs(f0))

    # save history
    hist.append({'feascond': feascond, 'gradcond': gradcond,
        'compcond': compcond, 'costcond': costcond, 'gamma': gamma,
        'stepsize': 0, 'obj': f / cost_mult, 'alphap': 0, 'alphad': 0})

    if verbose:
        s = '-sc' if step_control else ''
        v = pipsver('all')
        print('Python Interior Point Solver - PIPS%s, Version %s, %s '
              '(MIPS %s)' % (s, v['Version'], v['Date'], v.get('MIPS', '')))
        if verbose > 1:
            print(" it    objective   step size   feascond     gradcond     "
                  "compcond     costcond  ")
            print("----  ------------ --------- ------------ ------------ "
                  "------------ ------------")
            print("%3d  %12.8g %10s %12g %12g %12g %12g" %
                (i, (f / cost_mult), "",
                 feascond, gradcond, compcond, costcond))

    if feascond < feastol and gradcond < gradtol and \
            compcond < comptol and costcond < costtol:
        converged = True
        if verbose:
            print("Converged!")

    # do Newton iterations
    while (not converged) and (i < max_it):
        # update iteration counter
        i += 1

        # compute update step
        lmbda = {"eqnonlin": lam[:neqnln], "ineqnonlin": mu[:niqnln]}
        if nonlinear:
            if hess_fcn is None:
                raise ValueError("pips: Hessian evaluation via finite "
                                 "differences not yet implemented; please "
                                 "provide your own hessian evaluation function")
            Lxx = hess_fcn(x, lmbda, cost_mult)
        else:
            _, _, d2f = f_fcn(x, True)      # cost
            Lxx = d2f * cost_mult
        Lxx = _compressed(Lxx, (nx, nx))

        zinv = 1.0 / z
        N = Lx + dh @ (zinv * (mu * h + gamma * e)) if niq else Lx
        ## KKT matrix on a pattern computed at the first iteration and
        ## rebuilt if the patterns of Lxx or the constraint Jacobians
        ## change; after two changes, assembled from sparse products each
        ## iteration instead
        if kkt_pattern is not None and not kkt_pattern.matches(Lxx, dh.A, dg.A):
            kkt_pattern = None
            kkt_rebuilds += 1
        if kkt_pattern is None and kkt_rebuilds < 2:
            kkt_pattern = _KKTPattern(Lxx, dh.A, Ai, dg.A, Ae)
        if kkt_pattern is not None:
            w = mu * zinv
            K = kkt_pattern.fill(Lxx, dh.A, w[:niqnln], w[niqnln:], dg.A)
        else:
            M = Lxx + dh.gram(mu * zinv) if niq else Lxx
            K = _kkt(M, dg.tocsr()) if neq else csc_matrix(M)
        ## spsolve (SuperLU, COLAMD ordering, partial pivoting) by default:
        ## the power flow's symmetric mode with minimum degree ordering on
        ## A'+A fills these matrices much more (16 times slower on
        ## case2383wp); see _test/test_speed_guards.py
        dxdlam = linsolve(K, np.concatenate([-N, -g]), linsolver or "SPSOLVE")

        if np.any(np.isnan(dxdlam)) or norm(dxdlam) > max_stepsize:
            if verbose:
                print("Numerically Failed")
            eflag = -1
            break
        dx = dxdlam[:nx]
        dlam = dxdlam[nx:nx + neq]
        dz = -h - z - dh.rmatvec(dx)
        dmu = -mu + zinv * (gamma * e - mu * dz)

        # optional step-size control
        sc = False
        if step_control:
            x1 = x + dx

            # evaluate cost, constraints, derivatives at x1
            f1, df1, h1, g1, dh1, dg1, _, _ = evaluate(x1)

            # check tolerance
            Lx1 = df1 + dg1 @ lam + dh1 @ mu
            maxh1 = np.max(h1) if len(h1) else 0.0
            feascond1 = max(_ninf(g1), maxh1) / (1 + max(_ninf(x1), _ninf(z)))
            gradcond1 = _ninf(Lx1) / (1 + max(_ninf(lam), _ninf(mu)))

            if (feascond1 > feascond) and (gradcond1 > gradcond):
                sc = True
        if sc:
            alpha = 1.0
            for j in range(max_red):
                dx1 = alpha * dx
                x1 = x + dx1
                f1, h1, g1 = constraints(x1)
                L1 = f1 + lam @ g1 + mu @ (h1 + z) - gamma * np.sum(np.log(z))
                if verbose > 2:
                    print("   %3d            %10g" % (-(j + 1), norm(dx1)))
                rho = (L1 - L) / (Lx @ dx1 + 0.5 * dx1 @ (Lxx @ dx1))
                if (rho > rho_min) and (rho < rho_max):
                    break
                else:
                    alpha = alpha / 2.0
            dx = alpha * dx
            dz = alpha * dz
            dlam = alpha * dlam
            dmu = alpha * dmu

        # do the update
        k = np.flatnonzero(dz < 0.0)
        alphap = min(xi * np.min(z[k] / -dz[k]), 1) if len(k) else 1.0
        k = np.flatnonzero(dmu < 0.0)
        alphad = min(xi * np.min(mu[k] / -dmu[k]), 1) if len(k) else 1.0
        x = x + alphap * dx
        z = z + alphap * dz
        lam = lam + alphad * dlam
        mu = mu + alphad * dmu
        if niq > 0:
            gamma = sigma * (z @ mu) / niq

        # evaluate cost, constraints, derivatives
        f, df, h, g, dh, dg, _, _ = evaluate(x)

        Lx = df + dg @ lam + dh @ mu
        maxh = np.max(h) if len(h) else 0.0
        feascond = max(_ninf(g), maxh) / (1 + max(_ninf(x), _ninf(z)))
        gradcond = _ninf(Lx) / (1 + max(_ninf(lam), _ninf(mu)))
        compcond = (z @ mu) / (1 + _ninf(x))
        costcond = float(abs(f - f0) / (1 + abs(f0)))

        hist.append({'feascond': feascond, 'gradcond': gradcond,
            'compcond': compcond, 'costcond': costcond, 'gamma': gamma,
            'stepsize': norm(dx), 'obj': f / cost_mult,
            'alphap': alphap, 'alphad': alphad})

        if verbose > 1:
            print("%3d  %12.8g %10.5g %12g %12g %12g %12g" %
                (i, (f / cost_mult), norm(dx), feascond, gradcond,
                 compcond, costcond))

        if feascond < feastol and gradcond < gradtol and \
                compcond < comptol and costcond < costtol:
            converged = True
            if verbose:
                print("Converged!")
        else:
            if np.any(np.isnan(x)) or (alphap < alpha_min) or \
                    (alphad < alpha_min) or (gamma < EPS) or (gamma > 1.0 / EPS):
                if verbose:
                    print("Numerically failed.")
                eflag = -1
                break
            f0 = f

            if step_control:
                L = f + lam @ g + mu @ (h + z) - gamma * np.sum(np.log(z))

    if verbose:
        if not converged:
            print("Did not converge in %d iterations." % i)

    # package results
    if eflag != -1:
        eflag = int(converged)

    if eflag == 0:
        message = 'Did not converge'
    elif eflag == 1:
        message = 'Converged'
    else:
        message = 'Numerically failed'

    output = {"iterations": i, "hist": hist, "message": message}

    # zero out multipliers on non-binding constraints
    mu[(h < -feastol) & (mu < mu_threshold)] = 0.0

    # un-scale cost and prices
    f = f / cost_mult
    lam = lam / cost_mult
    mu = mu / cost_mult

    # re-package multipliers into struct
    lam_lin = lam[neqnln:neq]           # lambda for linear constraints
    mu_lin = mu[niqnln:niq]             # mu for linear constraints
    kl = np.flatnonzero(lam_lin < 0.0)  # lower bound binding
    ku = np.flatnonzero(lam_lin > 0.0)  # upper bound binding

    mu_l = np.zeros(nx + nA)
    mu_l[ieq[kl]] = -lam_lin[kl]
    mu_l[igt] = mu_lin[nlt:nlt + ngt]
    mu_l[ibx] = mu_lin[nlt + ngt + nbx:nlt + ngt + nbx + nbx]

    mu_u = np.zeros(nx + nA)
    mu_u[ieq[ku]] = lam_lin[ku]
    mu_u[ilt] = mu_lin[:nlt]
    mu_u[ibx] = mu_lin[nlt + ngt:nlt + ngt + nbx]

    lmbda = {'mu_l': mu_l[nx:], 'mu_u': mu_u[nx:],
             'lower': mu_l[:nx], 'upper': mu_u[:nx]}

    if niqnln > 0:
        lmbda['ineqnonlin'] = mu[:niqnln]
    if neqnln > 0:
        lmbda['eqnonlin'] = lam[:neqnln]

    solution = {"x": x, "f": f, "eflag": eflag,
                "output": output, "lmbda": lmbda}

    return solution
