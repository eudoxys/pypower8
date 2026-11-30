# pypower8 Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""@private Reader for MATPOWER case files (`.m`)

MATPOWER 8.1 ships its case data as MATLAB functions that fill an `mpc`
struct. This reader takes the scalar, matrix, and cell array assignments
`mpc.NAME = ...;` from such a file without running MATLAB code, so the
MATPOWER data files can be used directly.
"""

import ast
import gzip
import operator
import re

import numpy as np

_ASSIGN = re.compile(r"\bmpc\.(\w+)\s*=\s*", re.ASCII)
_BARE = re.compile(r"(?m)^\s*(baseMVA|bus|gen|branch|areas|gencost)\s*=\s*", re.ASCII)

def _strip_comments(text):
    out = []
    for line in text.splitlines():
        quote = False
        for i, ch in enumerate(line):
            if ch == "'":
                quote = not quote
            elif ch == "%" and not quote:
                line = line[:i]
                break
        out.append(line)
    return "\n".join(out)

_NAMES = {"inf": np.inf, "Inf": np.inf, "nan": np.nan, "NaN": np.nan, "pi": np.pi}
_FUNCS = {"sqrt": np.sqrt, "exp": np.exp, "abs": abs}
_BINOPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
           ast.Div: operator.truediv, ast.Pow: operator.pow, ast.BitXor: operator.pow}

def _eval(node):
    """Arithmetic on numbers, `pi`, `Inf`, `NaN`, and `sqrt()` only"""
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id in _NAMES:
        return _NAMES[node.id]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = _eval(node.operand)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        return _BINOPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and node.func.id in _FUNCS and len(node.args) == 1:
        return float(_FUNCS[node.func.id](_eval(node.args[0])))
    raise ValueError("unsupported expression")

def _number(token):
    token = token.strip()
    try:
        return float(token)
    except ValueError:
        pass
    try:
        return _eval(ast.parse(token.replace("^", "**"), mode="eval"))
    except (SyntaxError, ValueError, ZeroDivisionError) as err:
        raise ValueError(f"could not convert {token!r} to a number") from err

def _matrix(body):
    rows = []
    for line in body.replace("...", " ").replace(";", "\n").splitlines():
        tokens = [t for t in re.split(r"[\s,]+", line.strip()) if t]
        if tokens:
            rows.append([_number(t) for t in tokens])
    if not rows:
        return np.zeros((0, 0))
    width = max(len(r) for r in rows)
    if any(len(r) != width for r in rows):
        raise ValueError("rows of different lengths")
    return np.array(rows, dtype=float)

def _cell(body):
    return [s for s in re.findall(r"'((?:[^']|'')*)'", body)]

def load_m(filename):
    """Read a MATPOWER case file (`.m` or gzipped `.m.gz`) and return the case dict

    Matrices are `numpy` arrays; `version` is a string; `baseMVA` is a
    float; cell arrays (e.g. `bus_name`) are lists of strings. Other
    statements (function calls, computed values) are ignored.
    """
    opener = gzip.open if str(filename).endswith(".gz") else open
    with opener(filename, "rt", encoding="utf-8", errors="replace") as fh:
        text = _strip_comments(fh.read())
    case = {}
    pos = 0
    pattern = _ASSIGN
    if _ASSIGN.search(text) is None:
        pattern = _BARE # version 1 file: bare variables, no struct
        case["version"] = "1"
    while True:
        m = pattern.search(text, pos)
        if m is None:
            break
        name = m.group(1)
        start = m.end()
        if start < len(text) and text[start] == "[":
            end = text.index("]", start)
            try:
                case[name] = _matrix(text[start + 1:end])
            except ValueError as err:
                raise ValueError(f"{filename}: mpc.{name}: {err}") from err
            pos = end + 1
        elif start < len(text) and text[start] == "{":
            end = text.index("}", start)
            case[name] = _cell(text[start + 1:end])
            pos = end + 1
        else:
            end = text.index(";", start)
            value = text[start:end].strip()
            if value.startswith("'") and value.endswith("'"):
                case[name] = value[1:-1]
            else:
                try:
                    case[name] = _number(value)
                except ValueError:
                    pass # computed value, not data
            pos = end + 1
    if "version" not in case:
        case["version"] = "2"
    case["version"] = str(case["version"]).split(".", maxsplit=1)[0]
    if "baseMVA" in case:
        case["baseMVA"] = float(case["baseMVA"])
    for key in ("bus", "gen", "branch", "gencost", "areas", "dcline", "dclinecost"):
        if key in case and case[key].ndim == 2 and case[key].size == 0:
            del case[key]
    return case
