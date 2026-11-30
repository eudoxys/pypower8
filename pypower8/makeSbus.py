# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Builds the vector of complex bus power injections.
"""

import numpy as np
from scipy.sparse import csr_matrix

from pypower8.idx_gen import GEN_BUS, PG, QG, GEN_STATUS
from pypower8.makeSdzip import makeSdzip


def makeSbus(baseMVA, bus, gen, ppopt=None, Vm=None, Sg=None, return_derivative=False):
    """Builds the vector of complex bus power injections.

    Returns the vector of complex bus power injections, that is, generation
    minus load. Power is expressed in per unit.

    C{makeSbus(baseMVA, bus, gen)} is the PYPOWER 5 call and returns the
    injections for constant power loads.

    MATPOWER 8.1 extensions: with C{ppopt}, loads are modeled with the ZIP
    fractions in C{EXP_SYS_WIDE_ZIP_LOADS_PW} and C{..._QW}, evaluated at
    the voltage magnitudes C{Vm} (1 p.u. when C{Vm} is C{None}); C{Sg}
    gives the generator injections (p.u.) instead of C{gen[:, PG]} and
    C{gen[:, QG]}; with C{return_derivative=True} the function returns
    instead the sparse derivative of C{Sbus} with respect to C{Vm} (the
    second output of MATPOWER's C{makeSbus}).

    @see: L{makeYbus}

    @author: Ray Zimmerman (PSERC Cornell)
    """
    nb = bus.shape[0]
    Sd = makeSdzip(baseMVA, bus, ppopt)

    if return_derivative:
        if Vm is None:
            return csr_matrix((nb, nb))
        d = -(Sd['i'] + 2 * Vm * Sd['z'])
        return csr_matrix((d, (np.arange(nb), np.arange(nb))), (nb, nb))

    ## generator injections at their buses
    on = np.flatnonzero(gen[:, GEN_STATUS] > 0)     ## which generators are on?
    gbus = gen[on, GEN_BUS].astype(np.intp)         ## what buses are they at?
    if Sg is not None:
        Sgon = np.asarray(Sg)[on]
    else:
        Sgon = (gen[on, PG] + 1j * gen[on, QG]) / baseMVA
    Sbusg = np.bincount(gbus, weights=Sgon.real, minlength=nb) + \
        1j * np.bincount(gbus, weights=Sgon.imag, minlength=nb)

    if Vm is None:
        Sbusd = Sd['p'] + Sd['i'] + Sd['z']
    else:
        Sbusd = Sd['p'] + Sd['i'] * Vm + Sd['z'] * Vm**2

    return Sbusg - Sbusd


class SbusFcn:
    """@private Voltage-dependent bus injection, called as MATPOWER 8.1
    calls the C{Sbus(Vm)} function handle that C{runpf} builds"""

    __slots__ = ("Sg", "Sp", "Si", "Sz", "zip")

    def __init__(self, baseMVA, bus, gen, ppopt=None):
        Sd = makeSdzip(baseMVA, bus, ppopt)
        self.Sg = makeSbus(baseMVA, bus, gen) + Sd['p'] + Sd['i'] + Sd['z']
        self.Sp, self.Si, self.Sz = Sd['p'], Sd['i'], Sd['z']
        self.zip = bool(np.any(self.Si) or np.any(self.Sz))

    def __call__(self, Vm=None):
        if Vm is None or not self.zip:
            return self.Sg - self.Sp - self.Si - self.Sz
        return self.Sg - self.Sp - self.Si * Vm - self.Sz * Vm**2

    def dSd_dVm(self, Vm):
        """Diagonal of the derivative of the load with respect to C{Vm}"""
        if not self.zip:
            return None
        return self.Si + 2 * Vm * self.Sz
