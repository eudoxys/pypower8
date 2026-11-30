# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Solves a DC power flow.
"""

import warnings

import numpy as np
from scipy.sparse import issparse, csr_matrix
from scipy.sparse.linalg import spsolve, MatrixRankWarning

from pypower8._common import as_index

VA_THRESHOLD = 1e5
"""Largest angle magnitude (radians) accepted as a solution (MATPOWER 8.1)"""


def dcpf(B, Pbus, Va0, ref, pv, pq, return_success=False):
    """Solves a DC power flow.

    Solves for the bus voltage angles at all but the reference bus, given the
    full system C{B} matrix and the vector of bus real power injections, the
    initial vector of bus voltage angles (in radians), and column vectors with
    the lists of bus indices for the swing bus, PV buses, and PQ buses,
    respectively. Returns a vector of bus voltage angles in radians.

    With C{return_success=True}, returns C{(Va, success)} as MATPOWER 8.1
    does, where C{success} is false when C{B} is singular or the solution
    has an angle larger than 1e5 radians in magnitude.

    @see: L{rundcpf}, L{runpf}

    @author: Carlos E. Murillo-Sanchez (PSERC Cornell & Universidad
    Autonoma de Manizales)
    @author: Ray Zimmerman (PSERC Cornell)
    """
    pvpq = np.r_[as_index(pv), as_index(pq)]
    ref = as_index(ref)
    Va0 = np.asarray(Va0, dtype=float).ravel()
    Pbus = np.asarray(Pbus, dtype=float).ravel()
    B = csr_matrix(B) if not issparse(B) else B.tocsr()

    ## initialize result vector
    Va = Va0.copy()
    success = True

    ## update angles for non-reference buses
    if len(pvpq):
        Bpvpq = B[pvpq, :]
        A = Bpvpq[:, pvpq].tocsc()
        b = Pbus[pvpq] - Bpvpq[:, ref] @ Va0[ref]
        with warnings.catch_warnings():
            warnings.simplefilter("error", MatrixRankWarning)
            try:
                Va[pvpq] = spsolve(A, b) if A.shape[0] > 1 else b / A.toarray()[0, 0]
            except (MatrixRankWarning, RuntimeError, ZeroDivisionError, FloatingPointError):
                Va[pvpq] = np.nan
                success = False
    if not np.all(np.isfinite(Va)) or np.max(np.abs(Va), initial=0) > VA_THRESHOLD:
        success = False

    return (Va, success) if return_success else Va
