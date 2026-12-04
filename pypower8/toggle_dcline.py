# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Enable, disable or check status of DC line modeling.

DC lines are modeled as a pair of linked dummy generators, one at each
terminal, added by the userfcn callbacks registered by `toggle_dcline`.
The model is the MATPOWER 8.1 `toggle_dcline` extension; it works for
AC and DC power flow (`runpf`, `rundcpf`) as well as AC and DC OPF
(`runopf`, `rundcopf`).

Examples
--------

    >>> import os
    >>> import pypower8
    >>> from pypower8.loadcase import loadcase
    >>> from pypower8.ppoption import ppoption
    >>> from pypower8.runopf import runopf
    >>> from pypower8.toggle_dcline import toggle_dcline
    >>> from pypower8.idx_dcline import PF, PT
    >>> casefile = os.path.join(os.path.dirname(pypower8.__file__),
    ...                         "_test", "data", "t_case9_dcline.m")
    >>> ppc = toggle_dcline(loadcase(casefile), 'on')
    >>> r = runopf(ppc, ppoption(VERBOSE=0, OUT_ALL=0))
    >>> r['dcline'][:, [PF, PT]].round(2).tolist()
    [[10.0, 8.9], [7.84, 7.84], [0.0, 0.0], [6.06, 5.75]]

Caveats
-------

  - Because the extension adds rows to the `gen` and `gencost` matrices
    while the problem is solved, take care when combining it with other
    extensions that deal with generators.

  - The callbacks take the PYPOWER 5.1.16 arguments (no `mpopt` argument,
    unlike MATPOWER 8.1).

References
----------

  - MATPOWER 8.1 `lib/toggle_dcline.m` and `lib/t/t_dcline.m`,
    https://github.com/MATPOWER/matpower
"""

from warnings import warn

import numpy as np
from scipy.sparse import csr_matrix, hstack, diags, eye as speye

from pypower8 import idx_dcline as c
from pypower8.add_userfcn import add_userfcn
from pypower8.remove_userfcn import remove_userfcn
from pypower8.isload import isload
from pypower8.pqcost import pqcost

from pypower8.idx_gen import MBASE, GEN_STATUS, PMIN, PMAX, GEN_BUS, PG, QG, \
    VG, QMIN, QMAX, MU_QMIN, MU_PMAX, MU_PMIN, MU_QMAX

from pypower8.idx_bus import BUS_TYPE, REF, PV
from pypower8.idx_cost import MODEL, POLYNOMIAL, NCOST


def toggle_dcline(ppc, on_off):
    """Enable, disable or check status of DC line modeling.

    Enables or disables a set of userfcn callbacks that implement DC lines
    as a pair of linked generators. While it uses the OPF extension
    mechanism, this implementation works for simple power flow as well as
    OPF problems.

    The callbacks expect a `'dcline'` key in the case dict, an ndc x 17
    matrix with the columns defined in `pypower8.idx_dcline`, where ndc is
    the number of DC lines, and optionally a `'dclinecost'` key, an ndc row
    matrix in `gencost` format giving the cost of the flow at the "from"
    end of each DC line.

    The `'int2ext'` callback stores the flow results in the `PF` to `VT`
    columns of `results['dcline']` and, after an OPF, the multipliers in
    columns `MU_PMIN` to `MU_QMAXT`.

    Arguments
    ---------

      - `ppc`: the case dict

      - `on_off`: `'on'` or `'off'` to enable or disable the callbacks, or
        `'status'` (new in MATPOWER 7.0) to ask whether they are enabled
        (case is ignored)

    Returns
    -------

      - the case dict, updated in place, for `'on'` and `'off'`; for
        `'status'`, 1 if DC line modeling is enabled and 0 otherwise

    Exceptions
    ----------

      - `ValueError`: the case has no `'dcline'` matrix with at least 17
        columns, `'dcline'` and `'dclinecost'` have different numbers of
        rows, `on_off` is not valid, or the callbacks are already enabled

    Warns
    -----

      - `UserWarning` when a DC line's loss can be negative within its flow
        limits (MATPOWER 8.1 check; PYPOWER 5.1.16 only checked for a
        negative `LOSS1`)
    """
    on_off = str(on_off).lower()
    if on_off == 'on':
        ## check for proper input data
        if 'dcline' not in ppc or np.ndim(ppc['dcline']) != 2 or \
                np.shape(ppc['dcline'])[1] < c.LOSS1 + 1:
            raise ValueError("toggle_dcline: case must contain a 'dcline' "
                             f"field, an ndc x {c.LOSS1 + 1} matrix.")
        if 'dclinecost' in ppc and \
                np.shape(ppc['dcline'])[0] != np.shape(ppc['dclinecost'])[0]:
            raise ValueError("toggle_dcline: number of rows in 'dcline' field "
                f"({np.shape(ppc['dcline'])[0]}) and 'dclinecost' field "
                f"({np.shape(ppc['dclinecost'])[0]}) do not match.")
        dc = np.asarray(ppc['dcline'], dtype=float)
        l0 = dc[:, c.LOSS0]
        l1 = dc[:, c.LOSS1]
        k = np.flatnonzero((l0 + l1 * dc[:, c.PMIN] < 0) |
                           (l0 + l1 * dc[:, c.PMAX] < 0))
        for kk in k:
            warn("toggle_dcline: loss can be negative for DC line from bus "
                 f"{dc[kk, c.F_BUS]:.0f} to {dc[kk, c.T_BUS]:.0f}")

        ## add callback functions
        ## note: assumes all necessary data included in 1st arg (ppc, om, results)
        ##       so, no additional explicit args are needed
        ppc = add_userfcn(ppc, 'ext2int', userfcn_dcline_ext2int)
        ppc = add_userfcn(ppc, 'formulation', userfcn_dcline_formulation)
        ppc = add_userfcn(ppc, 'int2ext', userfcn_dcline_int2ext)
        ppc = add_userfcn(ppc, 'printpf', userfcn_dcline_printpf)
        ppc = add_userfcn(ppc, 'savecase', userfcn_dcline_savecase)
        ppc['userfcn'].setdefault('status', {})['dcline'] = 1
    elif on_off == 'off':
        ppc = remove_userfcn(ppc, 'savecase', userfcn_dcline_savecase)
        ppc = remove_userfcn(ppc, 'printpf', userfcn_dcline_printpf)
        ppc = remove_userfcn(ppc, 'int2ext', userfcn_dcline_int2ext)
        ppc = remove_userfcn(ppc, 'formulation', userfcn_dcline_formulation)
        ppc = remove_userfcn(ppc, 'ext2int', userfcn_dcline_ext2int)
        if 'userfcn' in ppc:
            ppc['userfcn'].setdefault('status', {})['dcline'] = 0
    elif on_off == 'status':
        return ppc.get('userfcn', {}).get('status', {}).get('dcline', 0)
    else:
        raise ValueError("toggle_dcline: 2nd argument must be 'on', 'off' or 'status'")

    return ppc


##-----  ext2int  ------------------------------------------------------
def userfcn_dcline_ext2int(ppc, args):  # pylint: disable=unused-argument
    """The 'ext2int' stage userfcn callback for DC lines.

    Prepares the input data for the formulation stage. It expects to find a
    `'dcline'` key in `ppc` as described in `toggle_dcline`. The optional
    `args` are not used. It adds two dummy generators for each in-service
    DC line, with the appropriate upper and lower generation bounds and
    corresponding entries in `gencost`. It also expands the columns of any
    `A` and `N` matrices accordingly, if present.
    """
    ## initialize some things
    havecost = 'dclinecost' in ppc
    o = ppc['order']

    ## save version with external indexing
    o['ext']['dcline'] = np.array(ppc['dcline'], dtype=float)
    if havecost:
        o['ext']['dclinecost'] = np.array(ppc['dclinecost'], dtype=float)

    ## work with only in-service DC lines
    on = np.flatnonzero(o['ext']['dcline'][:, c.BR_STATUS] > 0)
    off = np.flatnonzero(o['ext']['dcline'][:, c.BR_STATUS] <= 0)
    o['dcline'] = {'status': {'on': on, 'off': off}}

    ## remove out-of-service DC lines
    dc = o['ext']['dcline'][on, :]
    if havecost:
        dcc = o['ext']['dclinecost'][on, :]
        ppc['dclinecost'] = dcc
    ndc = dc.shape[0]          ## number of in-service DC lines

    ##-----  convert stuff to internal indexing  -----
    e2i = o['bus']['e2i']
    dc[:, c.F_BUS] = e2i[dc[:, c.F_BUS].astype(int)]
    dc[:, c.T_BUS] = e2i[dc[:, c.T_BUS].astype(int)]
    ppc['dcline'] = dc

    ##-----  create gens to represent DC line terminals  -----
    ## ensure consistency of initial values of PF, PT and losses
    ## (for simple power flow cases)
    dc[:, c.PT] = dc[:, c.PF] - (dc[:, c.LOSS0] + dc[:, c.LOSS1] * dc[:, c.PF])

    ## create gens
    fg = np.zeros((ndc, ppc['gen'].shape[1]))
    fg[:, MBASE]        = 100
    fg[:, GEN_STATUS]   =  dc[:, c.BR_STATUS]  ## status (should be all 1's)
    fg[:, PMIN]         = -np.inf
    fg[:, PMAX]         =  np.inf
    tg = fg.copy()
    fg[:, GEN_BUS]      =  dc[:, c.F_BUS]      ## from bus
    tg[:, GEN_BUS]      =  dc[:, c.T_BUS]      ## to bus
    fg[:, PG]           = -dc[:, c.PF]         ## flow (extracted at "from")
    tg[:, PG]           =  dc[:, c.PT]         ## flow (injected at "to")
    fg[:, QG]           =  dc[:, c.QF]         ## VAr injection at "from"
    tg[:, QG]           =  dc[:, c.QT]         ## VAr injection at "to"
    fg[:, VG]           =  dc[:, c.VF]         ## voltage set-point at "from"
    tg[:, VG]           =  dc[:, c.VT]         ## voltage set-point at "to"
    k = dc[:, c.PMIN] >= 0                     ## min positive direction flow
    fg[k, PMAX]         = -dc[k, c.PMIN]       ## constrain at "from" end
    k = dc[:, c.PMAX] >= 0                     ## max positive direction flow
    fg[k, PMIN]         = -dc[k, c.PMAX]       ## constrain at "from" end
    k = dc[:, c.PMIN] < 0                      ## max negative direction flow
    tg[k, PMIN]         =  dc[k, c.PMIN]       ## constrain at "to" end
    k = dc[:, c.PMAX] < 0                      ## min negative direction flow
    tg[k, PMAX]         =  dc[k, c.PMAX]       ## constrain at "to" end
    fg[:, QMIN]         =  dc[:, c.QMINF]      ## "from" VAr injection lower lim
    fg[:, QMAX]         =  dc[:, c.QMAXF]      ## "from" VAr injection upper lim
    tg[:, QMIN]         =  dc[:, c.QMINT]      ##  "to"  VAr injection lower lim
    tg[:, QMAX]         =  dc[:, c.QMAXT]      ##  "to"  VAr injection upper lim

    ## fudge PMAX a bit if necessary to avoid triggering
    ## dispatchable load constant power factor constraints
    fg[isload(fg), PMAX] = -1e-6
    tg[isload(tg), PMAX] = -1e-6

    ## set all terminal buses to PV (except ref bus)
    refbus = np.flatnonzero(ppc['bus'][:, BUS_TYPE] == REF)
    ppc['bus'][dc[:, c.F_BUS].astype(int), BUS_TYPE] = PV
    ppc['bus'][dc[:, c.T_BUS].astype(int), BUS_TYPE] = PV
    ppc['bus'][refbus, BUS_TYPE] = REF

    ## expand A and N, if present
    nb = ppc['bus'].shape[0]
    ng = ppc['gen'].shape[0]
    for key in ('A', 'N'):
        if key in ppc and ppc[key] is not None and np.prod(np.shape(ppc[key])) > 0:
            M = csr_matrix(ppc[key])
            m, n = M.shape
            pad = csr_matrix((m, 2 * ndc))
            if n >= 2 * nb + 2 * ng:    ## assume AC dimensions
                ppc[key] = hstack([M[:, :2 * nb + ng], pad,
                                   M[:, 2 * nb + ng:2 * nb + 2 * ng], pad,
                                   M[:, 2 * nb + 2 * ng:]], format='csr')
            else:                       ## assume DC dimensions
                ppc[key] = hstack([M[:, :nb + ng], pad, M[:, nb + ng:]],
                                  format='csr')

    ## append dummy gens
    ppc['gen'] = np.r_[ppc['gen'], fg, tg]

    ## gencost
    if 'gencost' in ppc and np.size(ppc['gencost']) > 0:
        ngcc = ppc['gencost'].shape[1]       ## number of gencost columns
        pc, qc = pqcost(ppc['gencost'], ng)  ## split out re/active costs
        if havecost:                         ## user has provided costs
            ndccc = dcc.shape[1]             ## number of dclinecost columns
            ccc = max(ngcc, ndccc)           ## number of columns in new gencost
            if ccc > ngcc:                   ## right zero-pad gencost
                pc = np.c_[pc, np.zeros((ng, ccc - ngcc))]
                if len(qc) > 0:              ## pad Qg costs, too
                    qc = np.c_[qc, np.zeros((ng, ccc - ngcc))]
                ngcc = ccc

            ## flip function across vertical axis and append to gencost
            ## (PF for DC line = -PG for dummy gen at "from" bus)
            rows = []
            for k in range(ndc):
                nc = int(dcc[k, NCOST])
                if dcc[k, MODEL] == POLYNOMIAL:
                    temp = dcc[k, NCOST + 1:NCOST + 1 + nc].copy()
                    ## flip sign on coefficients of odd terms
                    ## (every other starting with linear term,
                    ##  that is, the next to last one)
                    temp[nc - 2::-2] = -temp[nc - 2::-2]
                else:  ## dcc[k, MODEL] == PW_LINEAR
                    temp = dcc[k, NCOST + 1:NCOST + 1 + 2 * nc].copy()
                    ## switch sign on horizontal coordinate
                    xx = -temp[0::2]
                    yy = temp[1::2]
                    temp[0::2] = xx[::-1]
                    temp[1::2] = yy[::-1]
                padding = np.zeros(ngcc - NCOST - 1 - len(temp))
                rows.append(np.r_[dcc[k, :NCOST + 1], temp, padding])
            pc = np.r_[pc, np.array(rows).reshape(ndc, ngcc)]
        ## zero cost row: "from" end gen without dclinecost, "to" end gen,
        ## and Qg costs at both ends
        dcgc = np.ones((ndc, 1)) * np.r_[[2, 0, 0, 2], np.zeros(ngcc - 4)]
        if not havecost:
            pc = np.r_[pc, dcgc]
        pc = np.r_[pc, dcgc]

        ## reassemble gencost
        if len(qc) > 0:
            ppc['gencost'] = np.r_[pc, qc, dcgc, dcgc]
        else:
            ppc['gencost'] = pc

    return ppc


##-----  formulation  --------------------------------------------------
def userfcn_dcline_formulation(om, args):  # pylint: disable=unused-argument
    """The 'formulation' stage userfcn callback for DC lines.

    Defines the linear constraints that link the dummy generators that
    represent each DC line. It expects to find a `'dcline'` key in the case
    dict stored in `om`; by the time it reaches this callback, it holds only
    in-service lines, with the from and to bus columns in internal indexing.
    The optional `args` are not used.

    If Pf, Pt and Ploss are the flow at the "from" end, the flow at the "to"
    end, and the loss, and L0 and L1 are the linear loss coefficients, then

        Pf - Ploss = Pt
        Ploss = L0 + L1 * Pf

    The dummy generator injections are Pgf = -Pf and Pgt = Pt, so

        -Pgf - (L0 - L1 * Pgf) = Pgt

    which is written as the constraint

        -L0 <= (1 - L1) * Pgf + Pgt <= -L0
    """
    ## initialize some things
    ppc = om.get_ppc()
    dc = ppc['dcline']
    ndc = dc.shape[0]                    ## number of in-service DC lines
    ng = ppc['gen'].shape[0] - 2 * ndc   ## number of original gens/disp loads

    ## constraints
    nL0 = -dc[:, c.LOSS0] / ppc['baseMVA']
    L1 = dc[:, c.LOSS1]
    Adc = hstack([csr_matrix((ndc, ng)), diags(1 - L1, 0, shape=(ndc, ndc)),
                  speye(ndc, ndc)], format='csr')

    ## add them to the model
    om.add_constraints('dcline', Adc, nL0, nL0, ['Pg'])

    return om


##-----  int2ext  ------------------------------------------------------
def userfcn_dcline_int2ext(results, args):  # pylint: disable=unused-argument
    """The 'int2ext' stage userfcn callback for DC lines.

    Converts the DC line data back to external indexing and stores the
    results. It expects to find a `'dcline'` key in `results` as described
    for the case dict above, and that the last 2*ndc rows of the `gen` and
    `gencost` matrices are the dummy generators of the in-service DC lines
    (ndc is the number of rows of `results['dcline']`). These rows are
    removed from `gen` and `gencost` (and the corresponding columns from any
    `A` and `N` matrices), and their PG, QG and VG are stored in the flow
    columns of the corresponding `dcline` rows. The optional `args` are not
    used.
    """
    ## initialize some things
    o = results['order']
    k = np.flatnonzero(o['ext']['dcline'][:, c.BR_STATUS])
    ndc = len(k)                            ## number of in-service DC lines
    ng = results['gen'].shape[0] - 2 * ndc  ## number of original gens/disp loads
    nb = results['bus'].shape[0]

    ## extract dummy gens
    fg = results['gen'][ng:ng + ndc, :]
    tg = results['gen'][ng + ndc:ng + 2 * ndc, :]

    ## remove dummy gens
    results['gen'] = results['gen'][:ng, :]
    if 'gencost' in results and np.size(results['gencost']) > 0:
        results['gencost'] = results['gencost'][:ng, :]

    ## delete corresponding columns from A and N, if present
    for key in ('A', 'N'):
        if key in results and results[key] is not None and \
                np.prod(np.shape(results[key])) > 0:
            M = csr_matrix(results[key])
            n = M.shape[1]
            if n >= 2 * nb + 2 * ng + 4 * ndc:  ## assume AC dimensions
                keep = np.r_[np.arange(2 * nb + ng),
                             2 * nb + ng + 2 * ndc + np.arange(ng),
                             np.arange(2 * nb + 2 * ng + 4 * ndc, n)]
            else:                               ## assume DC dimensions
                keep = np.r_[np.arange(nb + ng), np.arange(nb + ng + 2 * ndc, n)]
            results[key] = M[:, keep]

    ## get the solved flows
    dc = results['dcline']
    if fg.shape[1] >= MU_QMIN + 1 and dc.shape[1] < c.MU_QMAXT + 1:
        dc = np.c_[dc, np.zeros((dc.shape[0], c.MU_QMAXT + 1 - dc.shape[1]))]
    dc[:, c.PF] = -fg[:, PG]
    dc[:, c.PT] =  tg[:, PG]
    dc[:, c.QF] =  fg[:, QG]
    dc[:, c.QT] =  tg[:, QG]
    dc[:, c.VF] =  fg[:, VG]
    dc[:, c.VT] =  tg[:, VG]
    if fg.shape[1] >= MU_QMIN + 1:
        dc[:, c.MU_PMIN ] = fg[:, MU_PMAX] + tg[:, MU_PMIN]
        dc[:, c.MU_PMAX ] = fg[:, MU_PMIN] + tg[:, MU_PMAX]
        dc[:, c.MU_QMINF] = fg[:, MU_QMIN]
        dc[:, c.MU_QMAXF] = fg[:, MU_QMAX]
        dc[:, c.MU_QMINT] = tg[:, MU_QMIN]
        dc[:, c.MU_QMAXT] = tg[:, MU_QMAX]

    ##-----  convert stuff back to external indexing  -----
    o.setdefault('int', {})['dcline'] = dc     ## save internal version
    ## copy results to external version
    ext = o['ext']['dcline'].copy()
    ext[k, c.PF:c.VT + 1] = dc[:, c.PF:c.VT + 1]
    if dc.shape[1] == c.MU_QMAXT + 1:
        if ext.shape[1] < c.MU_QMAXT + 1:
            ext = np.c_[ext, np.zeros((ext.shape[0], c.MU_QMAXT + 1 - ext.shape[1]))]
        ext[k, c.MU_PMIN:c.MU_QMAXT + 1] = dc[:, c.MU_PMIN:c.MU_QMAXT + 1]
    results['dcline'] = ext                    ## use external version
    if 'dclinecost' in o['ext']:
        results['dclinecost'] = o['ext']['dclinecost']

    return results


##-----  printpf  ------------------------------------------------------
def userfcn_dcline_printpf(results, fd, ppopt, args):  # pylint: disable=unused-argument
    """The 'printpf' stage userfcn callback for DC lines.

    Pretty-prints the DC line results. It expects a results dict, a file
    object and a pypower8 options dict. The optional `args` are not used.
    """
    ## options
    OUT_ALL = ppopt['OUT_ALL']
    OUT_BRANCH = OUT_ALL == 1 or (OUT_ALL == -1 and ppopt['OUT_BRANCH'])
    if OUT_ALL == -1:
        OUT_ALL_LIM = ppopt['OUT_ALL_LIM']
    elif OUT_ALL == 1:
        OUT_ALL_LIM = 2
    else:
        OUT_ALL_LIM = 0
    if OUT_ALL_LIM == -1:
        OUT_LINE_LIM = ppopt['OUT_LINE_LIM']
    else:
        OUT_LINE_LIM = OUT_ALL_LIM
    ctol = ppopt['OPF_VIOLATION']   ## constraint violation tolerance
    ptol = 1e-4                     ## tolerance for displaying shadow prices

    ##-----  print results  -----
    dc = results['dcline']
    ndc = dc.shape[0]
    has_mu = dc.shape[1] >= c.MU_QMAXT + 1
    kk = np.flatnonzero(dc[:, c.BR_STATUS] != 0)
    if OUT_BRANCH:
        fd.write('\n================================================================================')
        fd.write('\n|     DC Line Data                                                             |')
        fd.write('\n================================================================================')
        fd.write('\n Line    From     To        Power Flow           Loss     Reactive Inj (MVAr)')
        fd.write('\n   #      Bus     Bus   From (MW)   To (MW)      (MW)       From        To   ')
        fd.write('\n------  ------  ------  ---------  ---------  ---------  ---------  ---------')
        loss = 0
        for k in range(ndc):
            if dc[k, c.BR_STATUS]:   ## status on
                fd.write('\n%5d%8d%8d%11.2f%11.2f%11.2f%11.2f%11.2f' %
                         (k + 1, dc[k, c.F_BUS], dc[k, c.T_BUS], dc[k, c.PF],
                          dc[k, c.PT], dc[k, c.PF] - dc[k, c.PT],
                          dc[k, c.QF], dc[k, c.QT]))
                loss = loss + dc[k, c.PF] - dc[k, c.PT]
            else:
                fd.write('\n%5d%8d%8d%11s%11s%11s%11s%11s' %
                         (k + 1, dc[k, c.F_BUS], dc[k, c.T_BUS],
                          '-  ', '-  ', '-  ', '-  ', '-  '))
        fd.write('\n                                              ---------')
        fd.write('\n                                     Total:%11.2f\n' % loss)

    def binding(k):
        return dc[k, c.PF] > dc[k, c.PMAX] - ctol or (has_mu and (
            dc[k, c.MU_PMIN] > ptol or dc[k, c.MU_PMAX] > ptol))

    if OUT_LINE_LIM == 2 or (OUT_LINE_LIM == 1 and any(binding(k) for k in kk)):
        fd.write('\n================================================================================')
        fd.write('\n|     DC Line Constraints                                                      |')
        fd.write('\n================================================================================')
        fd.write('\n Line    From     To          Minimum        Actual Flow       Maximum')
        fd.write('\n   #      Bus     Bus    Pmin mu     Pmin       (MW)       Pmax      Pmax mu ')
        fd.write('\n------  ------  ------  ---------  ---------  ---------  ---------  ---------')
        for k in range(ndc):
            if OUT_LINE_LIM == 2 or (OUT_LINE_LIM == 1 and binding(k)):
                if dc[k, c.BR_STATUS]:   ## status on
                    fd.write('\n%5d%8d%8d' % (k + 1, dc[k, c.F_BUS], dc[k, c.T_BUS]))
                    if has_mu and dc[k, c.MU_PMIN] > ptol:
                        fd.write('%11.3f' % dc[k, c.MU_PMIN])
                    else:
                        fd.write('%11s' % '-  ')
                    fd.write('%11.2f%11.2f%11.2f' %
                             (dc[k, c.PMIN], dc[k, c.PF], dc[k, c.PMAX]))
                    if has_mu and dc[k, c.MU_PMAX] > ptol:
                        fd.write('%11.3f' % dc[k, c.MU_PMAX])
                    else:
                        fd.write('%11s' % '-  ')
                else:
                    fd.write('\n%5d%8d%8d%11s%11s%11s%11s%11s' %
                             (k + 1, dc[k, c.F_BUS], dc[k, c.T_BUS],
                              '-  ', '-  ', '-  ', '-  ', '-  '))
        fd.write('\n')

    return results


##-----  savecase  -----------------------------------------------------
def userfcn_dcline_savecase(ppc, fd, prefix, args):  # pylint: disable=unused-argument
    """The 'savecase' stage userfcn callback for DC lines.

    Writes the Python code that sets the `'dcline'` (and, if present,
    `'dclinecost'`) key of the case dict in a case file written by
    `savecase`. It expects a case dict, a file object and the case variable
    name (usually `'ppc'`). The optional `args` are not used.
    """
    indent = '    '
    indent2 = indent * 2
    dc = np.asarray(ppc['dcline'], dtype=float)
    ncols = dc.shape[1]
    fd.write('\n%s##-----  DC Line Data  -----##\n' % indent)
    fd.write('%s# fbus tbus status Pf Pt Qf Qt Vf Vt Pmin Pmax QminF QmaxF '
             'QminT QmaxT loss0 loss1' % indent)
    template = '%d, %d, %d' + ', %.9g' * 14
    if ncols >= c.MU_QMAXT + 1:
        fd.write(' muPmin muPmax muQminF muQmaxF muQminT muQmaxT')
        template += ', %.4f' * 6
        nsave = c.MU_QMAXT + 1
    else:
        nsave = c.LOSS1 + 1
    fd.write("\n%s%s['dcline'] = array([\n" % (indent, prefix))
    for row in dc[:, :nsave]:
        fd.write('%s[%s],\n' % (indent2, template % tuple(row)))
    fd.write('%s])\n' % indent)
    if 'dclinecost' in ppc and np.size(ppc['dclinecost']) > 0:
        fd.write('\n%s## DC line cost data\n' % indent)
        fd.write("%s%s['dclinecost'] = array([\n" % (indent, prefix))
        for row in np.asarray(ppc['dclinecost'], dtype=float):
            fd.write('%s[%s],\n' % (indent2, ', '.join('%.9g' % v for v in row)))
        fd.write('%s])\n' % indent)

    return ppc
