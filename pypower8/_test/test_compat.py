"""API compatibility with PYPOWER 5.1.16 as vendored in `arras` (`arras._pypower`)

`data/pypower516_api.json` lists, for each `arras._pypower` module, its
public functions with their parameters, its classes, and the values of the
`idx_*` constants. It was written from `arras._pypower` (PYPOWER 5.1.16).

pypower8 is a drop-in replacement when, for every listed module, the module
exists, every function exists, and each PYPOWER call still binds: the
PYPOWER parameters come first, in the same order and with the same names,
parameters that had defaults still have them, and any new parameters have
defaults.
"""

import importlib
import inspect
import json
import os

import pytest

DATA = os.path.join(os.path.dirname(__file__), "data")

with open(os.path.join(DATA, "pypower516_api.json"), encoding="utf-8") as fh:
    API = json.load(fh)

FUNCTIONS = [(m, f, spec) for m, entry in sorted(API.items())
             for f, spec in sorted(entry.items()) if isinstance(spec, list)]
CONSTANTS = [(m, c, v) for m, entry in sorted(API.items())
             for c, v in sorted(entry.items()) if isinstance(v, (int, float))]

@pytest.mark.parametrize("module", sorted(API))
def test_module_exists(module):
    """Every arras._pypower module is a pypower8 module"""
    importlib.import_module(f"pypower8.{module}")

@pytest.mark.parametrize("module,name,spec", FUNCTIONS,
                         ids=[f"{m}.{f}" for m, f, _ in FUNCTIONS])
def test_signature(module, name, spec):
    """Every PYPOWER call binds to the pypower8 function"""
    obj = getattr(importlib.import_module(f"pypower8.{module}"), name)
    if inspect.isclass(obj):
        params = list(inspect.signature(obj.__init__).parameters.values())[1:]
    else:
        params = list(inspect.signature(obj).parameters.values())
    old_positional = [p for p in spec if p[1] in ("POSITIONAL_OR_KEYWORD", "POSITIONAL_ONLY")]
    new_positional = [p for p in params if p.kind.name in ("POSITIONAL_OR_KEYWORD", "POSITIONAL_ONLY")]
    has_varargs = any(p.kind.name == "VAR_POSITIONAL" for p in params)
    if not has_varargs:
        assert len(new_positional) >= len(old_positional), "fewer positional parameters"
        for (old_name, _, old_default), new in zip(old_positional, new_positional):
            assert new.name == old_name, f"parameter {new.name} was {old_name}"
            if old_default:
                assert new.default is not inspect.Parameter.empty, f"{old_name} lost its default"
        for new in new_positional[len(old_positional):]:
            assert new.default is not inspect.Parameter.empty, f"new parameter {new.name} has no default"
    if any(p[1] == "VAR_POSITIONAL" for p in spec):
        assert has_varargs, "*args removed"
    if any(p[1] == "VAR_KEYWORD" for p in spec):
        assert any(p.kind.name == "VAR_KEYWORD" for p in params), "**kwargs removed"

@pytest.mark.parametrize("module,name,value", CONSTANTS,
                         ids=[f"{m}.{c}" for m, c, _ in CONSTANTS])
def test_index_constants(module, name, value):
    """Column index constants are unchanged"""
    assert getattr(importlib.import_module(f"pypower8.{module}"), name) == value

def test_classes():
    """Classes of arras._pypower exist in pypower8"""
    for module, entry in API.items():
        mod = importlib.import_module(f"pypower8.{module}")
        for name, spec in entry.items():
            if spec == "class":
                assert inspect.isclass(getattr(mod, name)), f"{module}.{name}"

with open(os.path.join(DATA, "pypower516_results.json"), encoding="utf-8") as fh:
    RESULTS = json.load(fh)

def _check_keys(got, expected):
    for key, kind in expected.items():
        assert key in got, f"missing result key {key}"
        if isinstance(kind, list):
            assert set(kind) <= set(got[key]), f"{key}: missing {set(kind) - set(got[key])}"
        elif kind in ("float", "int", "bool"):
            assert isinstance(got[key], (float, int)), f"{key} is {type(got[key]).__name__}"
        elif kind == "ndarray":
            assert hasattr(got[key], "shape"), f"{key} is {type(got[key]).__name__}"

def test_result_keys():
    """runpf and runopf results have every key PYPOWER returns"""
    from pypower8.runpf import runpf # pylint: disable=import-outside-toplevel
    from pypower8.runopf import runopf # pylint: disable=import-outside-toplevel
    from pypower8.ppoption import ppoption # pylint: disable=import-outside-toplevel
    from pypower8.case9 import case9 # pylint: disable=import-outside-toplevel
    from pypower8.case30 import case30 # pylint: disable=import-outside-toplevel
    ppopt = ppoption(VERBOSE=0, OUT_ALL=0)
    pf = runpf(case9(), ppopt)
    assert len(pf) == RESULTS["runpf_len"]
    _check_keys(pf[0], RESULTS["runpf"])
    _check_keys(runopf(case30(), ppopt), RESULTS["runopf"])
    _check_keys(runopf(case30(), ppoption(ppopt, PF_DC=True)), RESULTS["runopf_dc"])
    assert set(RESULTS["ppoption"]) <= set(ppopt)
