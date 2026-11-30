# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Updates bus, gen, branch data structures to match power flow soln.
"""

import numpy as np

from pypower8.idx_bus import VM, VA, PD, QD, BUS_TYPE, PQ
from pypower8.idx_gen import GEN_BUS, GEN_STATUS, PG, QG, QMIN, QMAX
from pypower8.idx_brch import F_BUS, T_BUS, BR_STATUS, PF, PT, QF, QT
from pypower8.makeSdzip import makeSdzip

EPS = np.finfo(float).eps


def _bus_load(bus, ppopt):
    """Pd and Qd (MW, MVAr) of the fixed loads at the bus voltage (ZIP)"""
    if ppopt is None or (ppopt.get("EXP_SYS_WIDE_ZIP_LOADS_PW") is None
                         and ppopt.get("EXP_SYS_WIDE_ZIP_LOADS_QW") is None):
        return bus[:, PD], bus[:, QD]
    Sd = makeSdzip(1, bus, ppopt)
    Vm = bus[:, VM]
    Sbusd = Sd['p'] + Sd['i'] * Vm + Sd['z'] * Vm**2
    return Sbusd.real, Sbusd.imag


def pfsoln(baseMVA, bus0, gen0, branch0, Ybus, Yf, Yt, V, ref, pv, pq, ppopt=None):
    """Updates bus, gen, branch data structures to match power flow soln.

    Port of MATPOWER 8.1 C{pfsoln}. Differences from PYPOWER 5.1.16:

      - generators at PQ buses keep their C{QG} (MATPOWER 7 and later), so
        that generators held at a reactive limit by C{runpf} report it;
      - the reactive power of several generators at one bus is split in
        proportion to their reactive ranges, with infinite limits replaced
        by a finite range (MATPOWER 8.1), instead of giving C{nan};
      - the local load (and C{ppopt} ZIP loads) is evaluated at the solved
        voltage;
      - the input arrays are copied, not modified in place.

    @author: Ray Zimmerman (PSERC Cornell)
    """
    ## initialize return values
    bus     = bus0.copy()
    gen     = gen0.copy()
    branch  = branch0.copy()
    V = np.asarray(V).ravel()
    ref = np.atleast_1d(np.asarray(ref, dtype=np.intp))

    ##----- update bus voltages -----
    bus[:, VM] = np.abs(V)
    bus[:, VA] = np.angle(V) * 180 / np.pi

    ##----- update Qg for gens at PV/slack buses and Pg for slack bus(es) -----
    ## generator info
    gbus_all = gen[:, GEN_BUS].astype(np.intp)
    on = np.flatnonzero((gen[:, GEN_STATUS] > 0) &     ## which generators are on?
                        (bus[gbus_all, BUS_TYPE] != PQ)) ## ... and not at PQ buses
    off = np.flatnonzero(gen[:, GEN_STATUS] <= 0)      ## which generators are off?
    gbus = gbus_all[on]                                ## what buses are they at?

    ## compute total injected bus powers
    Ybus = Ybus.tocsr()
    Sbus = V[gbus] * np.conj(Ybus[gbus, :] @ V)

    ## update Qg for generators at PV/slack buses
    gen[off, QG] = 0                                   ## zero out off-line Qg
    Pd_gbus, Qd_gbus = _bus_load(bus[gbus, :], ppopt)
    gen[on, QG] = Sbus.imag * baseMVA + Qd_gbus        ## inj Q + local Qd

    ## ... at this point any buses with more than one generator will have
    ## the total Q dispatch for the bus assigned to each generator. This
    ## must be split between them. We do it first equally, then in proportion
    ## to the reactive range of the generator.
    if len(on) > 1:
        nb = bus.shape[0]
        ngg_bus = np.bincount(gbus, minlength=nb)      ## gens at each bus
        ngg = ngg_bus[gbus]                            ## gens at this gen's bus
        gen[on, QG] = gen[on, QG] / ngg
        if np.any(ngg > 1):
            Qmin = gen[on, QMIN].copy()
            Qmax = gen[on, QMAX].copy()
            M = np.abs(gen[on, QG])
            M[~np.isinf(Qmax)] += np.abs(Qmax[~np.isinf(Qmax)])
            M[~np.isinf(Qmin)] += np.abs(Qmin[~np.isinf(Qmin)])
            M = np.bincount(gbus, weights=M, minlength=nb)[gbus] ## sum at bus
            Qmin[Qmin == np.inf] = M[Qmin == np.inf]
            Qmin[Qmin == -np.inf] = -M[Qmin == -np.inf]
            Qmax[Qmax == np.inf] = M[Qmax == np.inf]
            Qmax[Qmax == -np.inf] = -M[Qmax == -np.inf]
            Qg_tot = np.bincount(gbus, weights=gen[on, QG], minlength=nb)
            Qg_min = np.bincount(gbus, weights=Qmin, minlength=nb)
            Qg_max = np.bincount(gbus, weights=Qmax, minlength=nb)
            gen[on, QG] = Qmin + \
                ((Qg_tot - Qg_min) / (Qg_max - Qg_min + EPS))[gbus] * (Qmax - Qmin)
            ## gens at buses with Qg range = 0
            ig = np.flatnonzero(np.abs(Qg_min - Qg_max)[gbus] < 10 * EPS)
            if len(ig):
                ib = np.unique(gbus[ig])
                mis = np.zeros(nb)
                mis[ib] = (Qg_tot[ib] - Qg_min[ib]) / ngg_bus[ib]
                gen[on[ig], QG] = Qmin[ig] + mis[gbus[ig]]

    ## update Pg for slack bus(es)
    ## inj P + local Pd
    for k in ref:
        refgen = np.flatnonzero(gbus == k)   ## which is(are) the reference gen(s)?
        if len(refgen) == 0:
            continue
        Pd_refk = _bus_load(bus[[k], :], ppopt)[0][0]
        gen[on[refgen[0]], PG] = Sbus[refgen[0]].real * baseMVA + Pd_refk
        if len(refgen) > 1:       ## more than one generator at this ref bus
            ## subtract off what is generated by other gens at this bus
            gen[on[refgen[0]], PG] -= gen[on[refgen[1:]], PG].sum()

    ##----- update/compute branch power flows -----
    out = np.flatnonzero(branch[:, BR_STATUS] == 0)     ## out-of-service branches
    br = np.flatnonzero(branch[:, BR_STATUS])           ## in-service branches
    Yf, Yt = Yf.tocsr(), Yt.tocsr()
    if len(br) == branch.shape[0]:
        If, It = Yf @ V, Yt @ V
    else:
        If, It = Yf[br, :] @ V, Yt[br, :] @ V
    ## complex power at "from" bus
    Sf = V[branch[br, F_BUS].astype(np.intp)] * np.conj(If) * baseMVA
    ## complex power injected at "to" bus
    St = V[branch[br, T_BUS].astype(np.intp)] * np.conj(It) * baseMVA
    branch[br, PF] = Sf.real
    branch[br, QF] = Sf.imag
    branch[br, PT] = St.real
    branch[br, QT] = St.imag
    branch[np.ix_(out, [PF, QF, PT, QT])] = 0

    return bus, gen, branch
