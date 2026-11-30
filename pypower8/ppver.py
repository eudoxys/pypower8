# pypower8 Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""Returns version info for the pypower8 installation.
"""

MATPOWER_VERSION = "8.1"
"""MATPOWER version that pypower8 ports"""

def ppver(*args): # pylint: disable=unused-argument
    """Returns version info for the current installation.

    Returns a dict with C{Name}, C{Version}, C{Release}, C{Date} (as
    PYPOWER's C{ppver} does), and C{MATPOWER}, the MATPOWER version that
    the solvers port.
    """
    try:
        import importlib.metadata # pylint: disable=import-outside-toplevel
        version = importlib.metadata.version("pypower8")
    except Exception: # pylint: disable=broad-exception-caught
        version = "dev"
    return {'Name': 'pypower8',
            'Version': version,
            'Release': '',
            'Date': '',
            'MATPOWER': MATPOWER_VERSION}
