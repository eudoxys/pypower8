# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Builds vectors of nominal complex bus power demands for ZIP loads.
"""

import numpy as np

from pypower8.idx_bus import PD, QD


def _weights(ppopt, key):
    w = None if ppopt is None else ppopt.get(key)
    if w is None:
        return None
    w = np.asarray(w, dtype=float).ravel()
    name = key.lower()
    if w.shape != (3,):
        raise ValueError(f"makeSdzip: '{name}' must be a 1 x 3 vector")
    if abs(w.sum() - 1) > np.finfo(float).eps * 4:
        raise ValueError(f"makeSdzip: elements of '{name}' must sum to 1")
    return w


def makeSdzip(baseMVA, bus, ppopt=None):
    """Builds vectors of nominal complex bus power demands for ZIP loads.

    Returns a dict with three fields, each an C{nb} vector: C{'p'} the
    constant power, C{'i'} the constant current, and C{'z'} the constant
    impedance parts of the complex load (p.u.) at 1 p.u. voltage. The
    fractions come from the C{EXP_SYS_WIDE_ZIP_LOADS_PW} and
    C{EXP_SYS_WIDE_ZIP_LOADS_QW} options (default: all constant power).

    Port of MATPOWER 8.1 C{makeSdzip}.
    """
    pw = _weights(ppopt, "EXP_SYS_WIDE_ZIP_LOADS_PW")
    qw = _weights(ppopt, "EXP_SYS_WIDE_ZIP_LOADS_QW")
    if pw is None:
        pw = np.array([1.0, 0.0, 0.0])
    if qw is None:
        qw = pw
    Pd = bus[:, PD] / baseMVA
    Qd = bus[:, QD] / baseMVA
    return {
        'z': Pd * pw[2] + 1j * Qd * qw[2],
        'i': Pd * pw[1] + 1j * Qd * qw[1],
        'p': Pd * pw[0] + 1j * Qd * qw[0],
        }


def has_zip_loads(ppopt):
    """@private True if the options make loads depend on voltage"""
    pw = _weights(ppopt, "EXP_SYS_WIDE_ZIP_LOADS_PW")
    qw = _weights(ppopt, "EXP_SYS_WIDE_ZIP_LOADS_QW")
    return (pw is not None and np.any(pw[1:3])) or \
        (qw is not None and np.any(qw[1:3]))
