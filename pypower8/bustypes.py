# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Builds index lists of each type of bus (REF, PV, PQ).
"""

import numpy as np

from pypower8.idx_bus import BUS_TYPE, REF, PV, PQ
from pypower8.idx_gen import GEN_BUS, GEN_STATUS


def bustypes(bus, gen):
    """Builds index lists of each type of bus (C{REF}, C{PV}, C{PQ}).

    Generators with "out-of-service" status are treated as L{PQ} buses with
    zero generation (regardless of C{Pg}/C{Qg} values in gen). Expects C{bus}
    and C{gen} have been converted to use internal consecutive bus numbering.

    Differences from PYPOWER 5.1.16: a case with neither a reference bus
    nor a PV bus with a generator in service raises C{ValueError} with a
    message, instead of C{IndexError}.

    @param bus: bus data
    @param gen: generator data
    @return: index lists of each bus type

    @author: Ray Zimmerman (PSERC Cornell)
    """
    nb = bus.shape[0]
    ## number of generators at each bus that are ON
    on = gen[:, GEN_STATUS] > 0
    bus_gen_status = np.bincount(gen[on, GEN_BUS].astype(np.intp),
                                 minlength=nb)[:nb] > 0
    btype = bus[:, BUS_TYPE]

    ## form index lists for slack, PV, and PQ buses
    ref = np.flatnonzero((btype == REF) & bus_gen_status)   ## ref bus index
    pv  = np.flatnonzero((btype == PV)  & bus_gen_status)   ## PV bus indices
    pq  = np.flatnonzero((btype == PQ) | ~bus_gen_status)   ## PQ bus indices

    ## pick a new reference bus if for some reason there is none (may have been
    ## shut down)
    if len(ref) == 0:
        if len(pv) == 0:
            raise ValueError('bustypes: no reference bus and no PV bus with '
                             'a generator in service')
        ref = pv[:1]        ## use the first PV bus
        pv = pv[1:]         ## take it off PV list

    return ref, pv, pq
