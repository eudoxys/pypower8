# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Runs a DC optimal power flow.
"""

from os.path import dirname, join

from pypower8.ppoption import ppoption
from pypower8.runopf import runopf


def rundcopf(casedata=None, ppopt=None, fname='', solvedcase=''):
    """Runs a DC optimal power flow.

    Same as L{runopf} with C{PF_DC} set to C{True}: returns the results
    dict.

    @see: L{runopf}, L{runduopf}

    @author: Ray Zimmerman (PSERC Cornell)
    """
    ## default arguments
    if casedata is None:
        casedata = join(dirname(__file__), 'case9')
    ppopt = ppoption(ppopt, PF_DC=True)

    return runopf(casedata, ppopt, fname, solvedcase)
