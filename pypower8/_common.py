# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). pypower8 additions
# Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""@private Helpers shared by the pypower8 power flow solvers

These are not part of the PYPOWER API.
"""

import sys
import warnings

import numpy as np
from scipy.sparse import csr_matrix, csc_matrix, issparse
from scipy.sparse.linalg import spsolve, splu, MatrixRankWarning

PF_ALG_NAMES = {
    1: "NR", 2: "FDXB", 3: "FDBX", 4: "GS", 5: "ZG",
    "NR": "NR", "NR-SP": "NR-SP", "NR-SC": "NR-SC", "NR-SH": "NR-SH",
    "NR-IP": "NR-IP", "NR-IC": "NR-IC", "NR-IH": "NR-IH",
    "FDXB": "FDXB", "FDBX": "FDBX", "GS": "GS", "ZG": "ZG",
    }
"""Power flow algorithm codes (PYPOWER integers and MATPOWER 8.1 names)"""

PF_ALG_TITLES = {
    "NR": "Newton", "NR-SP": "Newton", "NR-SC": "Newton-SC",
    "NR-SH": "Newton-SH", "NR-IP": "Newton-IP", "NR-IC": "Newton-IC",
    "NR-IH": "Newton-IH", "FDXB": "fast-decoupled, XB",
    "FDBX": "fast-decoupled, BX", "GS": "Gauss-Seidel",
    "ZG": "Implicit Z-bus Gauss",
    }
"""Names printed for each algorithm"""

def pf_alg(ppopt):
    """Return the MATPOWER 8.1 name of the power flow algorithm in `ppopt`"""
    alg = ppopt["PF_ALG"]
    if isinstance(alg, str):
        alg = alg.upper()
    else:
        try:
            alg = int(alg)
        except (TypeError, ValueError) as err:
            raise ValueError(f"invalid power flow algorithm {alg!r}") from err
    if alg not in PF_ALG_NAMES:
        raise ValueError(f"'{alg}' is not a valid power flow algorithm; "
                         "see PF_ALG in ppoption()")
    return PF_ALG_NAMES[alg]

FLOW_LIM_S, FLOW_LIM_P, FLOW_LIM_I, FLOW_LIM_P2 = 0, 1, 2, 3
"""`OPF_FLOW_LIM` codes: apparent power, real power, current, real power squared"""

_FLOW_LIM_NAMES = {"S": FLOW_LIM_S, "P": FLOW_LIM_P, "I": FLOW_LIM_I, "2": FLOW_LIM_P2}

def flow_lim(ppopt):
    """Return the branch flow limit code of `ppopt` (`FLOW_LIM_*`)

    `OPF_FLOW_LIM` is 0 to 3 or MATPOWER 8.1's `opf.flow_lim` letter:
    `'S'` (0, |S| <= RATE_A), `'P'` (1, P <= RATE_A at each end, signed and
    not squared), `'I'` (2, |I| <= RATE_A at 1 p.u. voltage), or `'2'`
    (3, P^2 <= RATE_A^2, PYPOWER's real power limit).
    """
    lim = ppopt["OPF_FLOW_LIM"]
    if isinstance(lim, str):
        key = lim.strip().upper()[:1]
        if key not in _FLOW_LIM_NAMES:
            raise ValueError(f"OPF_FLOW_LIM {lim!r} is not one of 'S', 'P', 'I', '2'")
        return _FLOW_LIM_NAMES[key]
    lim = int(lim)
    if lim not in (0, 1, 2, 3):
        raise ValueError(f"OPF_FLOW_LIM {lim} is not one of 0, 1, 2, 3")
    return lim

def as_index(x):
    """Return `x` as a 1-D integer index array"""
    return np.asarray(x, dtype=np.intp).ravel()

class ConstantSbus:
    """Bus injection that does not depend on voltage, called as MATPOWER 8.1
    calls its `Sbus(Vm)` function handle"""
    __slots__ = ("S", "zip")
    def __init__(self, S):
        self.S = np.asarray(S, dtype=complex).ravel()
        self.zip = False
    def __call__(self, Vm=None):
        return self.S
    def dSd_dVm(self, Vm): # pylint: disable=unused-argument
        """Derivative of the load with respect to Vm (none)"""
        return None

def sbus_fcn(Sbus):
    """Return `Sbus` as a callable `Sbus(Vm)`

    PYPOWER passes `Sbus` as a vector; MATPOWER 8.1 passes a function of
    the voltage magnitudes (for voltage dependent ZIP loads). Both are
    accepted. A callable may have a `dSd_dVm(Vm)` method that returns the
    diagonal of the derivative of the load with respect to `Vm` (the
    negative of the second return value of MATPOWER's `makeSbus`).
    """
    if callable(Sbus):
        return Sbus
    return ConstantSbus(Sbus)

def dSd_dVm(Sbus, Vm):
    """Diagonal of the derivative of the load with respect to `Vm`, or
    `None` when the load does not depend on voltage"""
    fcn = getattr(Sbus, "dSd_dVm", None)
    return None if fcn is None else fcn(Vm)

def to_csr(A):
    """Return `A` as a CSR matrix with sorted indices and no duplicates"""
    if not issparse(A):
        A = csr_matrix(A)
    else:
        A = A.tocsr()
    if not A.has_sorted_indices:
        A = A.sorted_indices()
    A.sum_duplicates()
    return A

def submatrix(A, rows, cols):
    """Rows and columns of a sparse matrix (faster than `A[ix_(r, c)]`)"""
    return A.tocsr()[rows, :].tocsc()[:, cols]

def linsolve(A, b, solver=""):
    """Solve `A x = b` for sparse `A` (MATPOWER `mplinsolve`)

    Returns `x`, with `nan` entries when `A` is singular.
    """
    solver = (solver or "").upper()
    if A.shape[0] == 0:
        return np.zeros(0)
    if not issparse(A):
        try:
            return np.linalg.solve(A, b)
        except np.linalg.LinAlgError:
            return np.full(A.shape[0], np.nan)
    if solver == "SPSOLVE":
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", MatrixRankWarning)
            return spsolve(csc_matrix(A), b)
    try:
        if solver == "SPLU":
            return splu(csc_matrix(A)).solve(b)
        ## default: SuperLU with minimum degree ordering on A'+A and a
        ## relaxed diagonal pivot threshold, which suits the structurally
        ## symmetric power flow and OPF matrices (10-25% faster than
        ## spsolve's COLAMD ordering on the MATPOWER cases)
        return splu(csc_matrix(A), permc_spec="MMD_AT_PLUS_A",
                    diag_pivot_thresh=0.1,
                    options={"SymmetricMode": True}).solve(b)
    except RuntimeError: # singular
        return np.full(A.shape[0], np.nan)

def write(text):
    """Print solver progress (to `sys.stdout` at call time, so redirection
    with `contextlib.redirect_stdout` works)"""
    sys.stdout.write(text)
