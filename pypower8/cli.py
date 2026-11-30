"""Command line interface

See `pypower8` for the command syntax.

Examples
--------

    pypower8 pf case9 -q

outputs

    case9 pf: converged in 4 iterations, 0.002 s

and

    pypower8 opf case30 -O OPF_FLOW_LIM=1 -o case30.txt

solves an AC OPF with real power flow limits and writes the MATPOWER report
to `case30.txt`.
"""

import sys
import argparse
import logging
import warnings
import importlib
from os.path import exists

_logger = logging.getLogger(__file__)

COMMANDS = {
    "pf": ("runpf", "AC (or DC with PF_DC=1) power flow"),
    "dcpf": ("rundcpf", "DC power flow"),
    "opf": ("runopf", "AC (or DC with PF_DC=1) optimal power flow"),
    "dcopf": ("rundcopf", "DC optimal power flow"),
}

def _value(text:str):
    """Option value: int, float, or string"""
    for kind in (int, float):
        try:
            return kind(text)
        except ValueError:
            pass
    return text

def _case(name:str):
    """A case file path, or the name of a case bundled with pypower8"""
    if exists(name) or exists(name + ".py") or exists(name + ".m") or exists(name + ".mat"):
        return name
    try:
        module = importlib.import_module(f"pypower8.{name}")
        return getattr(module, name)()
    except (ImportError, AttributeError) as err:
        raise ValueError(f"case '{name}' not found") from err

def main(argv:list[str]|None=None) -> int:
    """Command line entry point

    Arguments
    ---------

      - `argv`: command line arguments (default `sys.argv[1:]`)

    Returns
    -------

      - `int`: exit code (0 on success, 1 on error, 2 if the solver did
        not converge)
    """
    parser = argparse.ArgumentParser(prog="pypower8",
        description="MATPOWER 8.1 power flow and optimal power flow",
        epilog="See https://www.eudoxys.com/pypower8 for full documentation.")
    parser.add_argument("command",choices=list(COMMANDS),
        help="; ".join(f"{k}: {v[1]}" for k,v in COMMANDS.items()))
    parser.add_argument("case",nargs="?",default="case9",
        help="case file (.py, .m, or .mat) or bundled case name (default case9)")
    parser.add_argument("-O","--option",action="append",default=[],metavar="NAME=VALUE",
        help="ppoption value, e.g. PF_ALG=2 (may be repeated)")
    parser.add_argument("-o","--output",default="",metavar="FILE",
        help="also write the printed report to FILE")
    parser.add_argument("-s","--save",default="",metavar="FILE",
        help="save the solved case to FILE (.py or .mat)")
    parser.add_argument("-q","--quiet",action="store_true",
        help="print a one-line summary instead of the full report")
    parser.add_argument("--version",action="version",version=f"%(prog)s {sys.modules[__package__].__version__}")
    parser.add_argument("-d","--debug",action="store_true",help="enable debug logging and traceback on exceptions")
    parser.add_argument("-w","--warning",action="store_true",help="enable warning messages from python")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if args.debug else logging.WARNING)
    if not args.warning:
        warnings.simplefilter("ignore")

    try:
        from pypower8.ppoption import ppoption # pylint: disable=import-outside-toplevel
        options = {}
        for item in args.option:
            if "=" not in item:
                raise ValueError(f"option '{item}' is not NAME=VALUE")
            name, value = item.split("=",1)
            options[name.strip().upper()] = _value(value.strip())
        if args.quiet:
            options.update(VERBOSE=0, OUT_ALL=0)
        ppopt = ppoption(**options)
        name, _ = COMMANDS[args.command]
        solver = getattr(importlib.import_module(f"pypower8.{name}"), name)
        results = solver(_case(args.case), ppopt, args.output, args.save)
        if isinstance(results, tuple):
            results = results[0]
        success = bool(results["success"])
        if args.quiet:
            its = results.get("iterations",
                results.get("raw",{}).get("output",{}).get("iterations","?"))
            state = "converged" if success else "did not converge"
            cost = f", f = {results['f']:.6g}" if "f" in results else ""
            print(f"{args.case} {args.command}: {state} in {its} iterations{cost}, {results['et']:.3f} s")
        return 0 if success else 2
    except Exception as err: # pylint: disable=broad-exception-caught
        if args.debug:
            raise
        print(f"ERROR [pypower8]: {err}",file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
