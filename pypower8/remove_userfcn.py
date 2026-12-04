# Copyright (c) 1996-2025, Power Systems Engineering Research Center (PSERC)
# and individual contributors (see LICENSE_MATPOWER). Python port based on
# PYPOWER 5.1.16, Copyright (c) 1996-2015 PSERC (see LICENSE_PYPOWER).
# pypower8 changes Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Removes a userfcn from the list to be called for a case.
"""


def remove_userfcn(ppc, stage, fcn):
    """Removes a userfcn from the list to be called for a case.

    Removes the last instance of the callback `fcn` registered for `stage`
    with `pypower8.add_userfcn`. Nothing is removed if `fcn` is not
    registered for `stage` (PYPOWER 5.1.16 raised `KeyError` when the case
    had no callbacks for `stage`).

    Arguments
    ---------

      - `ppc`: the case dict

      - `stage`: the name of the callback stage

      - `fcn`: the callback function to remove

    Returns
    -------

      - the case dict `ppc`, updated in place

    See also `pypower8.add_userfcn`, `pypower8.run_userfcn`,
    `pypower8.toggle_dcline`.
    """
    callbacks = ppc.get('userfcn', {}).get(stage, [])

    for k in range(len(callbacks) - 1, -1, -1):
        if callbacks[k]['fcn'] == fcn:
            del callbacks[k]
            break

    return ppc
