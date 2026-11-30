# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Runs a power flow.
"""

import sys
from os.path import dirname, join
from time import perf_counter

import numpy as np

from pypower8.bustypes import bustypes
from pypower8.ext2int import ext2int
from pypower8.loadcase import loadcase
from pypower8.ppoption import ppoption
from pypower8.ppver import ppver
from pypower8.makeBdc import makeBdc
from pypower8.makeSbus import makeSbus, SbusFcn
from pypower8.makeSdzip import has_zip_loads
from pypower8.dcpf import dcpf
from pypower8.makeYbus import makeYbus
from pypower8.newtonpf import newtonpf
from pypower8.newtonpf_S_cart import newtonpf_S_cart
from pypower8.newtonpf_S_hybrid import newtonpf_S_hybrid
from pypower8.newtonpf_I_polar import newtonpf_I_polar
from pypower8.newtonpf_I_cart import newtonpf_I_cart
from pypower8.newtonpf_I_hybrid import newtonpf_I_hybrid
from pypower8.fdpf import fdpf
from pypower8.gausspf import gausspf
from pypower8.makeB import makeB
from pypower8.pfsoln import pfsoln
from pypower8.printpf import printpf
from pypower8.savecase import savecase
from pypower8.int2ext import int2ext
from pypower8._common import pf_alg, PF_ALG_TITLES, write

from pypower8.idx_bus import VM, VA, GS, BUS_TYPE, PV, PQ, REF
from pypower8.idx_brch import PF, PT, QF, QT
from pypower8.idx_gen import PG, QG, VG, QMAX, QMIN, GEN_BUS, GEN_STATUS

NEWTON = {
    (0, 0): newtonpf, (0, 1): newtonpf_S_cart, (0, 2): newtonpf_S_hybrid,
    (1, 0): newtonpf_I_polar, (1, 1): newtonpf_I_cart, (1, 2): newtonpf_I_hybrid,
    }
"""Newton solver for each (PF_CURRENT_BALANCE, PF_V_CARTESIAN)"""

NEWTON_ALG = {
    'NR-SP': (0, 0), 'NR-SC': (0, 1), 'NR-SH': (0, 2),
    'NR-IP': (1, 0), 'NR-IC': (1, 1), 'NR-IH': (1, 2),
    }
"""Formulation set by each MATPOWER 8.1 Newton algorithm name"""


def runpf(casedata=None, ppopt=None, fname='', solvedcase=''):
    """Runs a power flow.

    Runs a power flow [full AC Newton's method by default] and optionally
    returns the solved values in the data matrices, a flag which is C{True} if
    the algorithm was successful in finding a solution, and the elapsed
    time in seconds. All input arguments are optional. If C{casename} is
    provided it specifies the name of the input data file or dict
    containing the power flow data. The default value is 'case9'.

    If the ppopt is provided it overrides the default PYPOWER options
    vector and can be used to specify the solution algorithm and output
    options among other things. If the 3rd argument is given the pretty
    printed output will be appended to the file whose name is given in
    C{fname}. If C{solvedcase} is specified the solved case will be written
    to a case file in PYPOWER format with the specified name. If C{solvedcase}
    ends with '.mat' it saves the case as a MAT-file otherwise it saves it
    as a Python-file.

    Returns C{(results, success)}, as PYPOWER does. C{results} also has
    C{'et'} (elapsed time, s), C{'success'}, and C{'iterations'} (total
    solver iterations, MATPOWER 8.1).

    If the C{ENFORCE_Q_LIMS} option is set to C{True} [default is false]
    then if any generator reactive power limit is violated after running
    the AC power flow, the corresponding bus is converted to a PQ bus, with
    Qg at the limit, and the case is re-run. The voltage magnitude at the
    bus will deviate from the specified value in order to satisfy the
    reactive power limit. If the reference bus is converted to PQ, the
    first remaining PV bus will be used as the slack bus for the next
    iteration. This may result in the real power output at this generator
    being slightly off from the specified values. With C{ENFORCE_Q_LIMS}
    set to 2, only the largest violation is converted at each step.

    This is the legacy core of MATPOWER 8.1 C{runpf}. Differences from
    PYPOWER 5.1.16:

      - the Newton formulations of MATPOWER 8.1 (C{PF_ALG} 'NR-SP',
        'NR-SC', 'NR-SH', 'NR-IP', 'NR-IC', 'NR-IH', or C{PF_CURRENT_BALANCE}
        and C{PF_V_CARTESIAN}) and its ZIP load model
        (C{EXP_SYS_WIDE_ZIP_LOADS_PW} and C{..._QW});
      - C{ENFORCE_Q_LIMS} works (it raises C{IndexError} in PYPOWER 5.1.16),
        keeps the generators at their limits in service at PQ buses as
        MATPOWER 8.1 does, and reports infeasibility only when every
        remaining generator violates a limit in the same direction;
      - a case with no buses, or a solver failure, gives C{success} 0
        instead of an exception; an unknown C{PF_ALG} raises C{ValueError};
      - the DC power flow reports failure for a singular B matrix;
      - nothing is printed when C{OUT_ALL} is 0 and C{VERBOSE} is 0.

    @author: Ray Zimmerman (PSERC Cornell)
    """
    ## default arguments
    if casedata is None:
        casedata = join(dirname(__file__), 'case9')
    ppopt = ppoption(ppopt)

    ## options
    verbose = ppopt["VERBOSE"]
    qlim = int(ppopt["ENFORCE_Q_LIMS"])   ## enforce Q limits on gens?
    dc = bool(ppopt["PF_DC"])             ## use DC formulation?
    alg = None if dc else pf_alg(ppopt)
    cb, vc = int(ppopt.get("PF_CURRENT_BALANCE", 0)), int(ppopt.get("PF_V_CARTESIAN", 0))
    if alg in NEWTON_ALG:
        cb, vc = NEWTON_ALG[alg]
    if alg is not None and not alg.startswith('NR') and (cb or vc):
        raise ValueError("runpf: power flow algorithm '%s' only supports "
                         "power balance, polar version, i.e. both "
                         "PF_CURRENT_BALANCE and PF_V_CARTESIAN must be 0" % alg)

    ## read data
    ppc = loadcase(casedata)

    ## add zero columns to branch for flows if needed
    if ppc["branch"].shape[1] < QT + 1:
        ppc["branch"] = np.c_[ppc["branch"],
                              np.zeros((ppc["branch"].shape[0],
                                        QT - ppc["branch"].shape[1] + 1))]

    ## convert to internal indexing
    ppc = ext2int(ppc)
    baseMVA, bus, gen, branch = \
        ppc["baseMVA"], ppc["bus"], ppc["gen"], ppc["branch"]

    t0 = perf_counter()
    its = 0
    success = False

    if bus.shape[0] > 0:
        ## get bus index lists of each type of bus
        ref, pv, pq = bustypes(bus, gen)

        ## generator info
        on = np.flatnonzero(gen[:, GEN_STATUS] > 0)  ## which generators are on?
        gbus = gen[on, GEN_BUS].astype(int)          ## what buses are they at?

        ##-----  run the power flow  -----
        if verbose > 0:
            v = ppver('all')
            write('\npypower8 Version %s (MATPOWER %s)' % (v["Version"], v["MATPOWER"]))

        if dc:                               # DC formulation
            if verbose > 0:
                write(' -- DC Power Flow\n')
            its = 1
            ## initial state
            Va0 = bus[:, VA] * (np.pi / 180)

            ## build B matrices and phase shift injections
            B, Bf, Pbusinj, Pfinj = makeBdc(baseMVA, bus, branch)

            ## compute complex bus power injections [generation - load]
            ## adjusted for phase shifters and real shunts
            Pbus = makeSbus(baseMVA, bus, gen).real - Pbusinj - bus[:, GS] / baseMVA

            ## "run" the power flow
            Va, success = dcpf(B, Pbus, Va0, ref, pv, pq, return_success=True)

            ## update data matrices with solution
            branch[:, [QF, QT]] = 0
            branch[:, PF] = (Bf @ Va + Pfinj) * baseMVA
            branch[:, PT] = -branch[:, PF]
            bus[:, VM] = 1
            bus[:, VA] = Va * (180 / np.pi)
            ## update Pg for slack generator (1st gen at ref bus)
            ## (note: other gens at ref bus are accounted for in Pbus)
            ##      Pg = Pinj + Pload + Gs
            ##      newPg = oldPg + newPinj - oldPinj
            refgen = np.zeros(len(ref), dtype=int)
            for k in range(len(ref)):
                temp = np.flatnonzero(gbus == ref[k])
                refgen[k] = on[temp[0]]
            gen[refgen, PG] = gen[refgen, PG] + (B[ref, :] @ Va - Pbus[ref]) * baseMVA
        else:                                ## AC formulation
            if verbose > 0:
                name = PF_ALG_TITLES[alg]
                if alg == 'NR' and (cb or vc):
                    name = 'Newton-%s%s' % ('I' if cb else 'S', 'PCH'[vc])
                write(' -- AC Power Flow (%s)\n' % name)

            ## ZIP loads are modeled only by the power balance formulations
            if has_zip_loads(ppopt) and (cb or vc or alg == 'GS'):
                import warnings # pylint: disable=import-outside-toplevel
                warnings.warn('runpf: %s does not support the ZIP load model; '
                              'converting to constant power loads' %
                              ('Gauss-Seidel' if alg == 'GS' else
                               'Newton (current or cartesian/hybrid version)'))
                ppopt = ppoption(ppopt, EXP_SYS_WIDE_ZIP_LOADS_PW=None,
                                 EXP_SYS_WIDE_ZIP_LOADS_QW=None)

            ## initial state
            V0 = bus[:, VM] * np.exp(1j * np.pi/180 * bus[:, VA])
            vcb = np.ones(V0.shape)    # create mask of voltage-controlled buses
            vcb[pq] = 0     # exclude PQ buses
            k = np.flatnonzero(vcb[gbus])     # in-service gens at v-c buses
            V0[gbus[k]] = gen[on[k], VG] / np.abs(V0[gbus[k]]) * V0[gbus[k]]

            if qlim:
                ref0 = ref                         ## save index and angle of
                Varef0 = bus[ref0, VA].copy()      ##   original reference bus(es)
                limited = np.zeros(0, dtype=int)   ## list of indices of gens @ Q lims
                fixedQg = np.zeros(gen.shape[0])   ## Qg of gens at Q limits

            ## build admittance matrices
            Ybus, Yf, Yt = makeYbus(baseMVA, bus, branch)

            repeat = True
            while repeat:
                ## function for computing V dependent complex bus power injections
                Sbus = SbusFcn(baseMVA, bus, gen, ppopt)

                ## run the power flow
                try:
                    if alg.startswith('NR'):
                        V, success, iterations = NEWTON[cb, vc](Ybus, Sbus, V0, ref, pv, pq, ppopt)
                    elif alg in ('FDXB', 'FDBX'):
                        Bp, Bpp = makeB(baseMVA, bus, branch, alg)
                        V, success, iterations = fdpf(Ybus, Sbus, V0, Bp, Bpp, ref, pv, pq, ppopt)
                    elif alg == 'GS':
                        V, success, iterations = gausspf(Ybus, Sbus(None), V0, ref, pv, pq, ppopt)
                    elif alg == 'ZG':
                        from pypower8.zgausspf import zgausspf # pylint: disable=import-outside-toplevel
                        Bpp = None if len(pv) == 0 else makeB(baseMVA, bus, branch, 'FDBX')[1]
                        V, success, iterations = zgausspf(Ybus, Sbus(None), V0, ref, pv, pq, Bpp, ppopt)
                except (ValueError, ArithmeticError, RuntimeError) as err:
                    if verbose:
                        write('\nrunpf: power flow failed: %s\n' % err)
                    success, iterations, V = False, 0, V0
                    break
                its = its + iterations

                ## update data matrices with solution
                bus, gen, branch = pfsoln(baseMVA, bus, gen, branch, Ybus, Yf, Yt,
                                          V, ref, pv, pq, ppopt)

                if success and qlim:    ## enforce generator Q limits
                    ## find gens with violated Q constraints
                    gen_on = gen[:, GEN_STATUS] > 0
                    mx = np.flatnonzero(gen_on & (gen[:, QG] > gen[:, QMAX] + ppopt["OPF_VIOLATION"]))
                    mn = np.flatnonzero(gen_on & (gen[:, QG] < gen[:, QMIN] - ppopt["OPF_VIOLATION"]))

                    if len(mx) > 0 or len(mn) > 0:  ## we have some Q limit violations
                        ## first check for INFEASIBILITY
                        infeas = np.union1d(mx, mn)
                        gtype = bus[gen[:, GEN_BUS].astype(int), BUS_TYPE]
                        remaining = np.flatnonzero(gen_on & ((gtype == PV) | (gtype == REF)))
                        if len(infeas) == len(remaining) and np.all(infeas == remaining) and \
                                (len(mx) == 0 or len(mn) == 0):
                            ## all remaining PV/REF gens are violating AND all are
                            ## violating same limit (all violating Qmin or all Qmax)
                            if verbose:
                                write('All %d remaining gens exceed their Q limits : '
                                      'INFEASIBLE PROBLEM\n' % len(infeas))
                            success = False
                            break

                        ## one at a time?
                        if qlim == 2:    ## fix largest violation, ignore the rest
                            k = np.argmax(np.r_[gen[mx, QG] - gen[mx, QMAX],
                                                gen[mn, QMIN] - gen[mn, QG]])
                            if k >= len(mx):
                                mn = mn[[k - len(mx)]]
                                mx = np.zeros(0, dtype=int)
                            else:
                                mx = mx[[k]]
                                mn = np.zeros(0, dtype=int)

                        if verbose and len(mx) > 0:
                            for g in mx:
                                write('Gen %d at upper Q limit, converting to PQ bus\n' % (g + 1))
                        if verbose and len(mn) > 0:
                            for g in mn:
                                write('Gen %d at lower Q limit, converting to PQ bus\n' % (g + 1))

                        ## save corresponding limit values
                        fixedQg[mx] = gen[mx, QMAX]
                        fixedQg[mn] = gen[mn, QMIN]
                        mx = np.r_[mx, mn].astype(int)

                        ## convert to PQ bus
                        gen[mx, QG] = fixedQg[mx]      ## set Qg to binding limit
                        gbus_mx = gen[mx, GEN_BUS].astype(int)
                        if len(ref) > 1 and np.any(bus[gbus_mx, BUS_TYPE] == REF):
                            raise ValueError('runpf: Sorry, pypower8 cannot enforce Q '
                                             'limits for slack buses in systems '
                                             'with multiple slacks.')
                        bus[gbus_mx, BUS_TYPE] = PQ   ## & set bus type to PQ

                        ## update bus index lists of each type of bus
                        ref_temp = ref
                        ref, pv, pq = bustypes(bus, gen)
                        if not np.array_equal(ref, ref_temp):
                            bus[ref, BUS_TYPE] = REF
                            bus[pv, BUS_TYPE] = PV
                            if verbose:
                                write('Bus %d is new slack bus\n' %
                                      ppc["order"]["bus"]["i2e"][ref[0]])
                        limited = np.r_[limited, mx].astype(int)
                        V0 = V      ## start next solve with current solution
                    else:
                        repeat = False ## no more generator Q limits violated
                else:
                    repeat = False     ## don't enforce generator Q limits, once is enough

            if qlim and len(limited) > 0:
                ## adjust voltage angles to make original ref bus correct
                if not np.array_equal(ref, ref0):
                    bus[:, VA] = bus[:, VA] - bus[ref0, VA] + Varef0
    elif verbose:
        write('Power flow not valid : case contains no connected buses\n')

    ppc["bus"], ppc["gen"], ppc["branch"] = bus, gen, branch
    ppc["et"] = perf_counter() - t0
    ppc["success"] = int(bool(success))
    ppc["iterations"] = its

    ##-----  output results  -----
    ## convert back to original bus numbering & print results
    results = int2ext(ppc)

    ## zero out result fields of out-of-service gens & branches
    if len(results["order"]["gen"]["status"]["off"]) > 0:
        results["gen"][np.ix_(results["order"]["gen"]["status"]["off"], [PG, QG])] = 0

    if len(results["order"]["branch"]["status"]["off"]) > 0:
        results["branch"][np.ix_(results["order"]["branch"]["status"]["off"], [PF, QF, PT, QT])] = 0

    if fname:
        try:
            with open(fname, "a", encoding="utf-8") as fd:
                printpf(results, fd, ppopt if ppopt["OUT_ALL"] != 0 else ppoption(ppopt, OUT_ALL=-1))
        except OSError as detail:
            sys.stderr.write("Error opening %s: %s.\n" % (fname, detail))
    printpf(results, sys.stdout, ppopt)

    ## save solved case
    if solvedcase:
        savecase(solvedcase, results)

    return results, results["success"]


if __name__ == '__main__':
    runpf()
