# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Appends a userfcn to the list to be called for a case.
"""

STAGES = ('ext2int', 'formulation', 'int2ext', 'printpf', 'savecase')
"""Names of the userfcn callback stages"""


def add_userfcn(ppc, stage, fcn, args=None, allow_multiple=False):
    """Appends a userfcn to the list to be called for a case.

    A userfcn is a callback function that is called automatically by
    pypower8 at one of several stages in a simulation. Each stage has a
    name, and by convention the name of a user-defined callback function
    ends with the name of the stage. The stages, where they are called, and
    the callback arguments are:

      1. `'ext2int'`: called from `ext2int` right after the case is
         converted from external to internal indexing, as
         `ppc = fcn(ppc, args)`. Typically used to reorder input data that
         the formulation stage needs in internal ordering.

      2. `'formulation'`: called from `opf_setup` after the OPF model `om`
         has the standard OPF formulation and before the solver runs, as
         `om = fcn(om, args)`. Used to add variables, constraints, or costs.

      3. `'int2ext'`: called from `int2ext` right before the results are
         converted from internal back to external indexing, as
         `results = fcn(results, args)`. Used to convert added results to
         external indexing.

      4. `'printpf'`: called from `printpf` after the standard report, as
         `results = fcn(results, fd, ppopt, args)`. Used to print added
         results.

      5. `'savecase'`: called from `savecase` when a case is saved to a
         Python file, after all other data, as
         `ppc = fcn(ppc, fd, prefix, args)`. Used to write non-standard
         case fields.

    Arguments
    ---------

      - `ppc`: the case dict; `ppc['userfcn'][stage]` is a list of dicts
        with key `'fcn'` (the callback) and, if `args` is not empty,
        `'args'`

      - `stage`: the name of the stage at which `fcn` is called (one of
        `STAGES`)

      - `fcn`: the callback function

      - `args`: (optional) the value passed to `fcn` as its last argument

      - `allow_multiple`: (optional) if true, allows the same function to be
        added more than once for a stage

    Returns
    -------

      - the case dict `ppc`, updated in place

    Exceptions
    ----------

      - `ValueError`: `stage` is not a valid stage name, or `fcn` is already
        registered for `stage` and `allow_multiple` is false. PYPOWER 5.1.16
        printed a message to stderr and added the callback anyway; pypower8
        follows MATPOWER 8.1 and raises.

    See also `pypower8.run_userfcn`, `pypower8.remove_userfcn`,
    `pypower8.toggle_dcline`.
    """
    if args is None:
        args = []

    if stage not in STAGES:
        raise ValueError(f"add_userfcn : '{stage}' is not the name of a valid callback stage")

    userfcn = ppc.setdefault('userfcn', {})
    callbacks = userfcn.setdefault(stage, [])
    if not allow_multiple:
        for cb in callbacks:
            if cb['fcn'] == fcn:
                name = getattr(fcn, '__name__', repr(fcn))
                raise ValueError(f"add_userfcn: the function '{name}' has already been added")

    entry = {'fcn': fcn}
    if len(args) > 0:
        entry['args'] = args
    callbacks.append(entry)

    return ppc
