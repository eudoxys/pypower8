# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Solves AC optimal power flow using PIPS.
"""

import numpy as np

from pypower8.pips import pips
from pypower8.makeYbus import makeYbus
from pypower8._acopf import ACOPF
from pypower8._common import flow_lim, FLOW_LIM_P

from pypower8.idx_bus import BUS_TYPE, REF, VA, VM, VMAX, VMIN, MU_VMAX, MU_VMIN, LAM_P, LAM_Q
from pypower8.idx_brch import F_BUS, T_BUS, RATE_A, PF, QF, PT, QT, MU_SF, MU_ST
from pypower8.idx_gen import GEN_BUS, PG, QG, VG, MU_PMAX, MU_PMIN, MU_QMAX, MU_QMIN
from pypower8.idx_cost import MODEL, PW_LINEAR, NCOST


def pipsopf_solver(om, ppopt, out_opt=None):
    """Solves AC optimal power flow using PIPS.

    Inputs are an OPF model object, a PYPOWER options vector and
    a dict containing keys (can be empty) for each of the desired
    optional output fields.

    Outputs are a C{results} dict, C{success} flag and C{raw} output dict.

    C{results} is a PYPOWER case dict (ppc) with the usual baseMVA, bus
    branch, gen, gencost fields, along with the following additional
    fields:
        - C{order}      see 'help ext2int' for details of this field
        - C{x}          final value of optimization variables (internal order)
        - C{f}          final objective function value
        - C{mu}         shadow prices on ...
            - C{var}
                - C{l}  lower bounds on variables
                - C{u}  upper bounds on variables
            - C{nln}
                - C{l}  lower bounds on nonlinear constraints
                - C{u}  upper bounds on nonlinear constraints
            - C{lin}
                - C{l}  lower bounds on linear constraints
                - C{u}  upper bounds on linear constraints

    C{success} is C{True} if solver converged successfully, C{False}
    otherwise.

    C{raw} is a raw output dict in form returned by MINOS
        - xr     final value of optimization variables
        - pimul  constraint multipliers
        - info   solver specific termination code
        - output solver specific output information

    Port of the MIPS path of MATPOWER 8.1 C{nlpopf_solver} for the power
    balance, polar voltage formulation. Differences from PYPOWER 5.1.16:

      - the starting point sets the voltage magnitudes midway between
        their limits, clipped to [0.5, 1.5] p.u. (MATPOWER 8.1);
      - the constraints and Hessian are evaluated by C{pypower8._acopf}
        on fixed sparsity patterns (same values, much less overhead);
      - C{OPF_FLOW_LIM} 1 (C{'P'}) limits the signed real power at each
        end, C{Pf <= RATE_A} and C{Pt <= RATE_A}, not squared, and its
        multipliers are those of these MW limits (MATPOWER 8.1); PYPOWER's
        C{|P| <= RATE_A} (squared) is C{OPF_FLOW_LIM} 3 (C{'2'}); with C{OPF_FLOW_LIM} 2
        (current) the Hessian uses only the constrained branches (PYPOWER
        uses all branches and fails when some are unconstrained);
      - a case with no branch rating no longer raises C{ValueError};
      - reactive power costs (C{gencost} rows C{ng+1} to C{2ng}) are
        included in the Hessian (PYPOWER drops the first of them);
      - ZIP loads (C{EXP_SYS_WIDE_ZIP_LOADS_PW}, C{..._QW}) are modeled;
      - C{MIPS_STEP_CONTROL} (or C{OPF_ALG} 565) enables step control and
        C{MIPS_LINSOLVER} selects the linear solver.

    @see: L{opf}, L{pips}

    @author: Ray Zimmerman (PSERC Cornell)
    @author: Carlos E. Murillo-Sanchez (PSERC Cornell & Universidad
    Autonoma de Manizales)
    """
    ##----- initialization -----
    ## optional output
    if out_opt is None:
        out_opt = {}

    ## options
    verbose = ppopt['VERBOSE']
    feastol = ppopt['PDIPM_FEASTOL']
    gradtol = ppopt['PDIPM_GRADTOL']
    comptol = ppopt['PDIPM_COMPTOL']
    costtol = ppopt['PDIPM_COSTTOL']
    max_it  = ppopt['PDIPM_MAX_IT']
    max_red = ppopt['SCPDIPM_RED_IT']
    step_control = (ppopt['OPF_ALG'] == 565) or bool(ppopt.get('MIPS_STEP_CONTROL', 0))
    if feastol == 0:
        feastol = ppopt['OPF_VIOLATION']
    opt = {  'feastol': feastol,
             'gradtol': gradtol,
             'comptol': comptol,
             'costtol': costtol,
             'max_it': max_it,
             'max_red': max_red,
             'step_control': step_control,
             'cost_mult': 1e-4,
             'verbose': verbose,
             'linsolver': ppopt.get('MIPS_LINSOLVER', '') }

    ## unpack data
    ppc = om.get_ppc()
    baseMVA, bus, gen, branch, gencost = \
        ppc["baseMVA"], ppc["bus"], ppc["gen"], ppc["branch"], ppc["gencost"]
    vv, _, nn, _ = om.get_idx()

    ## problem dimensions
    nb = bus.shape[0]          ## number of buses
    nl = branch.shape[0]       ## number of branches
    ny = om.getN('var', 'y')   ## number of piece-wise linear costs

    ## linear constraints
    A, l, u = om.linear_constraints()

    ## bounds on optimization vars
    _, xmin, xmax = om.getv()

    ## build admittance matrices
    Ybus, Yf, Yt = makeYbus(baseMVA, bus, branch)

    ## try to select an interior initial point (MATPOWER 8.1)
    ll, uu = xmin.copy(), xmax.copy()
    ll[xmin == -np.inf] = -1e10   ## replace Inf with numerical proxies
    uu[xmax ==  np.inf] =  1e10
    x0 = (ll + uu) / 2            ## set x0 mid-way between bounds
    k = np.flatnonzero((xmin == -np.inf) & (xmax < np.inf))   ## if only bounded above
    x0[k] = xmax[k] - 1                                       ## set just below upper bound
    k = np.flatnonzero((xmin > -np.inf) & (xmax == np.inf))   ## if only bounded below
    x0[k] = xmin[k] + 1                                       ## set just above lower bound
    Varefs = bus[bus[:, BUS_TYPE] == REF, VA] * (np.pi / 180)
    Vmax = np.minimum(bus[:, VMAX], 1.5)
    Vmin = np.maximum(bus[:, VMIN], 0.5)
    x0[vv["i1"]["Va"]:vv["iN"]["Va"]] = Varefs[0] if len(Varefs) else 0  ## angles set to first reference angle
    x0[vv["i1"]["Vm"]:vv["iN"]["Vm"]] = (Vmax + Vmin) / 2                ## voltage magnitudes
    if ny > 0:
        ipwl = np.flatnonzero(gencost[:, MODEL] == PW_LINEAR)
        c = gencost[ipwl, (NCOST + 2 * gencost[ipwl, NCOST]).astype(int)]  ## largest y-value in CCV data
        x0[vv["i1"]["y"]:vv["iN"]["y"]] = max(c) + 0.1 * abs(max(c))

    ## find branches with flow limits
    il = np.flatnonzero((branch[:, RATE_A] != 0) & (branch[:, RATE_A] < 1e10))
    nl2 = len(il)           ## number of constrained lines

    ##-----  run opf  -----
    model = ACOPF(om, ppopt, Ybus, Yf, Yt)
    solution = pips(model.cost, x0, A, l, u, xmin, xmax,
                    model.constraints, model.hessian, opt)
    x, f, info, lmbda, output = solution["x"], solution["f"], \
            solution["eflag"], solution["lmbda"], solution["output"]

    success = (info > 0)

    ## update solution data
    Va = x[vv["i1"]["Va"]:vv["iN"]["Va"]]
    Vm = x[vv["i1"]["Vm"]:vv["iN"]["Vm"]]
    Pg = x[vv["i1"]["Pg"]:vv["iN"]["Pg"]]
    Qg = x[vv["i1"]["Qg"]:vv["iN"]["Qg"]]
    V = Vm * np.exp(1j * Va)

    ##-----  calculate return values  -----
    ## update voltages & generator outputs
    bus[:, VA] = Va * 180 / np.pi
    bus[:, VM] = Vm
    gen[:, PG] = Pg * baseMVA
    gen[:, QG] = Qg * baseMVA
    gen[:, VG] = Vm[gen[:, GEN_BUS].astype(int)]

    ## compute branch flows
    Sf = V[branch[:, F_BUS].astype(int)] * np.conj(Yf @ V)  ## cplx pwr at "from" bus, p.u.
    St = V[branch[:, T_BUS].astype(int)] * np.conj(Yt @ V)  ## cplx pwr at "to" bus, p.u.
    branch[:, PF] = Sf.real * baseMVA
    branch[:, QF] = Sf.imag * baseMVA
    branch[:, PT] = St.real * baseMVA
    branch[:, QT] = St.imag * baseMVA

    ## line constraint is on the square of the limit, except for 'P',
    ## so we must fix multipliers
    muSf = np.zeros(nl)
    muSt = np.zeros(nl)
    if nl2 > 0:
        ineq = lmbda["ineqnonlin"]
        if flow_lim(ppopt) == FLOW_LIM_P:
            muSf[il] = ineq[:nl2]
            muSt[il] = ineq[nl2:nl2 + nl2]
        else:
            muSf[il] = 2 * ineq[:nl2] * branch[il, RATE_A] / baseMVA
            muSt[il] = 2 * ineq[nl2:nl2 + nl2] * branch[il, RATE_A] / baseMVA

    ## update Lagrange multipliers
    bus[:, MU_VMAX]  = lmbda["upper"][vv["i1"]["Vm"]:vv["iN"]["Vm"]]
    bus[:, MU_VMIN]  = lmbda["lower"][vv["i1"]["Vm"]:vv["iN"]["Vm"]]
    gen[:, MU_PMAX]  = lmbda["upper"][vv["i1"]["Pg"]:vv["iN"]["Pg"]] / baseMVA
    gen[:, MU_PMIN]  = lmbda["lower"][vv["i1"]["Pg"]:vv["iN"]["Pg"]] / baseMVA
    gen[:, MU_QMAX]  = lmbda["upper"][vv["i1"]["Qg"]:vv["iN"]["Qg"]] / baseMVA
    gen[:, MU_QMIN]  = lmbda["lower"][vv["i1"]["Qg"]:vv["iN"]["Qg"]] / baseMVA

    bus[:, LAM_P] = \
        lmbda["eqnonlin"][nn["i1"]["Pmis"]:nn["iN"]["Pmis"]] / baseMVA
    bus[:, LAM_Q] = \
        lmbda["eqnonlin"][nn["i1"]["Qmis"]:nn["iN"]["Qmis"]] / baseMVA
    branch[:, MU_SF] = muSf / baseMVA
    branch[:, MU_ST] = muSt / baseMVA

    ## package up results
    nlnN = om.getN('nln')

    ## extract multipliers for nonlinear constraints
    kl = np.flatnonzero(lmbda["eqnonlin"] < 0)
    ku = np.flatnonzero(lmbda["eqnonlin"] > 0)
    nl_mu_l = np.zeros(nlnN)
    nl_mu_u = np.r_[np.zeros(2 * nb), muSf, muSt]
    nl_mu_l[kl] = -lmbda["eqnonlin"][kl]
    nl_mu_u[ku] =  lmbda["eqnonlin"][ku]

    mu = {
      'var': {'l': lmbda["lower"], 'u': lmbda["upper"]},
      'nln': {'l': nl_mu_l, 'u': nl_mu_u},
      'lin': {'l': lmbda["mu_l"], 'u': lmbda["mu_u"]} }

    results = ppc
    results["bus"], results["branch"], results["gen"], \
        results["om"], results["x"], results["mu"], results["f"] = \
            bus, branch, gen, om, x, mu, f

    pimul = np.r_[
        results["mu"]["nln"]["l"] - results["mu"]["nln"]["u"],
        results["mu"]["lin"]["l"] - results["mu"]["lin"]["u"],
        -np.ones(int(ny > 0)),
        results["mu"]["var"]["l"] - results["mu"]["var"]["u"],
    ]
    raw = {'xr': x, 'pimul': pimul, 'info': info, 'output': output}

    return results, success, raw
