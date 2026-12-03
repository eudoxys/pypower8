# pypower8 Copyright (c) 2026 Eudoxys Sciences LLC (see LICENSE).

"""@private Reader for MATPOWER case files (`.m`)

MATPOWER 8.1 ships its case data as MATLAB functions that fill an `mpc`
struct. This reader takes the scalar, matrix, and cell array assignments
`mpc.NAME = ...;` from such a file without running MATLAB code, so the
MATPOWER data files can be used directly.

Some MATPOWER data files change the data after the matrices, e.g.
`case33bw` converts loads from kW to MW and branch impedances from ohms
to per unit. The reader interprets the small set of statements these files
use: column names from `idx_bus`, `idx_gen`, `idx_brch` and `idx_cost`,
scalar variables, indexed updates `mpc.NAME(rows, cols) = expr;`, and
`if`/`elseif`/`else`/`end` blocks. Expressions may use arithmetic,
comparisons, `&`, `|`, `[...]` lists, `:`, indexing of `mpc` fields, and
`sqrt`, `exp`, `abs`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`,
`isinf`, `isnan`, `find`. Any other statement that changes `mpc` raises
`ValueError`, so a file is never read with some of its changes skipped.
"""

import ast
import gzip
import operator
import re

import numpy as np

from pypower8 import idx_bus, idx_gen, idx_brch, idx_cost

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

def _statements(text):
    """Split comment-free MATLAB text into statements at `;`, `,` and line
    ends outside brackets and strings (continuations `...` joined)"""
    text = re.sub(r"\.\.\.[^\n]*(\n|$)", " ", text)
    out, buf, depth, quote = [], [], 0, False
    prev = ""
    for ch in text:
        if quote:
            buf.append(ch)
            if ch == "'":
                quote = False
        elif ch == "'" and not (prev.isalnum() or prev in ")]}_.'"):
            quote = True
            buf.append(ch)
        elif ch in "([{":
            depth += 1
            buf.append(ch)
        elif ch in ")]}":
            depth -= 1
            buf.append(ch)
        elif depth == 0 and ch in ";,\n":
            stmt = "".join(buf).strip()
            if stmt:
                out.append(stmt)
            buf = []
        else:
            buf.append(ch)
        if not ch.isspace():
            prev = ch
    stmt = "".join(buf).strip()
    if stmt:
        out.append(stmt)
    return out

class _Unsupported(ValueError):
    """A statement or expression the reader does not interpret"""

def _idx_names(module, codes):
    """MATLAB (1-based) values of the names of a pypower8 `idx_*` module"""
    return {name: value if name in codes else value + 1
            for name, value in vars(module).items() if name.isupper() and isinstance(value, int)}

_IDX = {
    "idx_bus": _idx_names(idx_bus, {"PQ", "PV", "REF", "NONE"}),
    "idx_gen": _idx_names(idx_gen, set()),
    "idx_brch": _idx_names(idx_brch, set()),
    "idx_cost": _idx_names(idx_cost, {"PW_LINEAR", "POLYNOMIAL"}),
    }

_COLON = object()

_ARRAY_FUNCS = {"sqrt": np.sqrt, "exp": np.exp, "abs": np.abs, "sin": np.sin,
                "cos": np.cos, "tan": np.tan, "asin": np.arcsin, "acos": np.arccos,
                "atan": np.arctan, "isinf": np.isinf, "isnan": np.isnan,
                "find": lambda x: np.flatnonzero(np.asarray(x).T.ravel()) + 1}
_COMPARE = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
            ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}

def _list(body):
    """`[a b c]` or `[a, b, c]` as a Python list (one row only)"""
    if ";" in body:
        raise _Unsupported("matrix expression")
    items = [t for t in re.split(r",|\s+", body.strip()) if t] if "," not in body \
        else [t.strip() for t in body.split(",")]
    return "[" + ",".join(items) + "]"

def _translate(expr):
    """MATLAB expression text to Python expression text"""
    for a, b in ((".^", "**"), ("^", "**"), (".*", "*"), ("./", "/"),
                 ("~=", "!="), ("&&", "&"), ("||", "|")):
        expr = expr.replace(a, b)
    if "~" in expr or "'" in expr:
        raise _Unsupported("operator")
    expr = re.sub(r"\[([^\[\]]*)\]", lambda m: _list(m.group(1)), expr)
    expr = re.sub(r"(?<=[(,])\s*:\s*(?=[,)])", "__colon__", expr)
    return expr

class _Interpreter:
    """Evaluates the supported statements against `case` (the mpc fields)"""

    def __init__(self, case):
        self.case = case
        self.vars = {}

    def eval(self, expr):
        """Value of a MATLAB expression (number or numpy array)"""
        try:
            tree = ast.parse(_translate(expr), mode="eval")
        except SyntaxError as err:
            raise _Unsupported(f"cannot parse {expr!r}") from err
        return self._eval(tree.body)

    def _field(self, name):
        if name not in self.case:
            raise _Unsupported(f"mpc.{name} is not defined")
        return self.case[name]

    def _index(self, node, n):
        value = self._eval(node)
        if value is _COLON:
            return np.arange(n)
        value = np.atleast_1d(np.asarray(value)).ravel()
        if value.dtype == bool:
            return np.flatnonzero(value)
        if np.any(value != np.round(value)) or np.any(value < 1):
            raise _Unsupported("index is not a positive integer")
        return value.astype(np.intp) - 1

    def indexes(self, name, args, grow=False):
        """Row and column indexes of `mpc.NAME(rows, cols)`"""
        value = np.asarray(self._field(name))
        if value.ndim != 2 or len(args) != 2:
            raise _Unsupported(f"mpc.{name} indexing")
        rows = self._index(args[0], value.shape[0])
        cols = self._index(args[1], value.shape[1])
        if not grow and ((len(rows) and rows.max() >= value.shape[0]) or
                         (len(cols) and cols.max() >= value.shape[1])):
            raise _Unsupported(f"index exceeds the size of mpc.{name}")
        return rows, cols

    def _eval(self, node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id == "__colon__":
                return _COLON
            if node.id in self.vars:
                return self.vars[node.id]
            if node.id in _NAMES:
                return _NAMES[node.id]
            raise _Unsupported(f"{node.id} is not defined")
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
                and node.value.id == "mpc":
            return self._field(node.attr)
        if isinstance(node, ast.Call) and not node.keywords:
            func = node.func
            if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) \
                    and func.value.id == "mpc":
                rows, cols = self.indexes(func.attr, node.args)
                return np.asarray(self.case[func.attr], dtype=float)[np.ix_(rows, cols)]
            if isinstance(func, ast.Name) and func.id in _ARRAY_FUNCS and len(node.args) == 1:
                return _ARRAY_FUNCS[func.id](self._eval(node.args[0]))
            raise _Unsupported("function call")
        if isinstance(node, ast.List):
            values = [np.atleast_1d(self._eval(e)).ravel() for e in node.elts]
            return np.concatenate(values) if values else np.zeros(0)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = self._eval(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp):
            left, right = self._eval(node.left), self._eval(node.right)
            if isinstance(node.op, ast.BitAnd):
                return np.logical_and(left, right)
            if isinstance(node.op, ast.BitOr):
                return np.logical_or(left, right)
            if type(node.op) in _BINOPS:
                if isinstance(node.op, ast.Mult) and np.size(left) > 1 and np.size(right) > 1:
                    raise _Unsupported("matrix product")
                return _BINOPS[type(node.op)](left, right)
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in _COMPARE:
            return _COMPARE[type(node.ops[0])](self._eval(node.left), self._eval(node.comparators[0]))
        raise _Unsupported("expression")

    def assign_indexed(self, name, args_text, rhs):
        """`mpc.NAME(args) = rhs`"""
        tree = ast.parse(_translate(f"mpc.{name}({args_text})"), mode="eval").body
        rows, cols = self.indexes(name, tree.args, grow=True)
        value = np.array(self._field(name), dtype=float)
        nr = max(value.shape[0], rows.max() + 1 if len(rows) else 0)
        nc = max(value.shape[1], cols.max() + 1 if len(cols) else 0)
        if (nr, nc) != value.shape:
            grown = np.zeros((nr, nc))
            grown[:value.shape[0], :value.shape[1]] = value
            value = grown
        rhs = np.asarray(self.eval(rhs), dtype=float)
        if rhs.size != 1:
            if rhs.size != len(rows) * len(cols):
                raise _Unsupported("sizes do not match")
            rhs = rhs.reshape(len(rows), len(cols))
        value[np.ix_(rows, cols)] = rhs
        self.case[name] = value

def _truth(value):
    value = np.asarray(value)
    return bool(value.size) and bool(np.all(value != 0))

_DATA = ("baseMVA", "bus", "gen", "branch", "gencost", "areas", "dcline", "dclinecost")
_STMT_MPC = re.compile(r"mpc\.(\w+)\s*=(?!=)\s*(.*)$", re.ASCII | re.S)
_STMT_MPC_INDEXED = re.compile(r"mpc\.(\w+)\s*\((.*)\)\s*=(?!=)\s*(.*)$", re.ASCII | re.S)
_STMT_VAR = re.compile(r"([A-Za-z]\w*)\s*=(?!=)\s*(.*)$", re.ASCII | re.S)
_STMT_IDX = re.compile(r"\[([\w\s,]*)\]\s*=\s*(idx_\w+)\s*$", re.ASCII)
_BLOCK_START = re.compile(r"(if|for|while|switch|try|parfor)\b\s*(.*)$", re.ASCII | re.S)

def _literal(name, value, filename):
    """Value of a data literal (`[...]`, `{...}`, `'...'`), or None"""
    if value.startswith("[") and value.endswith("]") and value.count("[") == 1:
        try:
            return _matrix(value[1:-1])
        except ValueError as err:
            raise ValueError(f"{filename}: mpc.{name}: {err}") from err
    if value.startswith("{") and value.endswith("}"):
        return _cell(value[1:-1])
    if value.startswith("'") and value.endswith("'") and value.count("'") == 2:
        return value[1:-1]
    return None

def load_m(filename):
    """Read a MATPOWER case file (`.m` or gzipped `.m.gz`) and return the case dict

    Matrices are `numpy` arrays; `version` is a string; `baseMVA` is a
    float; cell arrays (e.g. `bus_name`) are lists of strings. Statements
    that change the data after it is assigned (unit conversions in
    `case33bw` and other distribution cases) are applied (see the module
    docstring); other statements that change `mpc` raise `ValueError`, and
    the remaining statements (function calls, plain variables) are ignored.
    """
    opener = gzip.open if str(filename).endswith(".gz") else open
    with opener(filename, "rt", encoding="utf-8", errors="replace") as fh:
        text = _strip_comments(fh.read())
    case = {}
    bare = _ASSIGN.search(text) is None
    if bare:
        case["version"] = "1" # version 1 file: bare variables, no struct
    run = _Interpreter(case)
    blocks = [] # per open block: [active, taken, supported]

    def refuse(stmt, why):
        raise ValueError(f"{filename}: unsupported statement {stmt!r} ({why})")

    for stmt in _statements(text):
        word = re.match(r"\w*", stmt).group(0)
        active = all(b[0] for b in blocks)
        supported = all(b[2] for b in blocks)
        if word == "function":
            continue
        if word in ("elseif", "else") and blocks:
            block = blocks[-1]
            outer = all(b[0] for b in blocks[:-1])
            if word == "else":
                block[0] = outer and not block[1]
            elif not block[1] and outer and block[2]:
                try:
                    block[0] = _truth(run.eval(stmt[6:].strip()))
                except _Unsupported:
                    block[0], block[2] = False, False
            else:
                block[0] = False
            block[1] = block[1] or block[0]
            continue
        if word == "end" and stmt == "end":
            if blocks:
                blocks.pop()
            continue
        m = _BLOCK_START.match(stmt)
        if m:
            if word == "if" and active and supported:
                try:
                    taken = _truth(run.eval(m.group(2).strip()))
                    blocks.append([taken, taken, True])
                except _Unsupported:
                    blocks.append([False, False, False])
            else:
                blocks.append([False, False, word == "if" and supported and not active])
            continue
        ## statements that may change the case data: refused if not understood
        target = re.match(r"mpc\s*(?:\.\s*(\w+)\s*([.(={]|$))?", stmt)
        writes_mpc = bool(target) and (target.group(1) is None or target.group(1) in _DATA) or \
            bool(bare and re.match(r"(baseMVA|bus|gen|branch|areas|gencost)\s*=(?!=)", stmt))
        if not supported:
            if writes_mpc:
                refuse(stmt, "inside a loop or an unsupported block")
            continue
        if not active:
            continue
        m = _STMT_IDX.match(stmt)
        if m:
            names = _IDX.get(m.group(2), {})
            for name in re.split(r"[\s,]+", m.group(1).strip()):
                if name in names:
                    run.vars[name] = float(names[name])
            continue
        if bare:
            m = _BARE.match(stmt + "\n")
            if m:
                name, value = m.group(1), stmt[m.end():].strip()
                lit = _literal(name, value, filename)
                case[name] = lit if lit is not None else run.eval(value)
                continue
        m = _STMT_MPC_INDEXED.match(stmt)
        if m and "=" not in m.group(2):
            try:
                run.assign_indexed(m.group(1), m.group(2), m.group(3).strip())
            except _Unsupported as err:
                if m.group(1) in _DATA:
                    refuse(stmt, err)
            continue
        m = _STMT_MPC.match(stmt)
        if m:
            name, value = m.group(1), m.group(2).strip()
            try:
                lit = _literal(name, value, filename)
            except ValueError:
                if name in _DATA:
                    raise
                continue # computed extra field, not data
            if lit is not None:
                case[name] = lit
                continue
            try:
                case[name] = run.eval(value)
            except _Unsupported as err:
                if name in _DATA:
                    refuse(stmt, err)
            continue
        if writes_mpc:
            refuse(stmt, "assignment to mpc")
        m = _STMT_VAR.match(stmt)
        if m:
            try:
                run.vars[m.group(1)] = run.eval(m.group(2).strip())
            except _Unsupported:
                run.vars.pop(m.group(1), None) # not data; fails if used later
    if "version" not in case:
        case["version"] = "2"
    case["version"] = str(case["version"]).split(".", maxsplit=1)[0]
    if "baseMVA" in case:
        case["baseMVA"] = float(np.asarray(case["baseMVA"]).ravel()[0])
    for key in ("bus", "gen", "branch", "gencost", "areas", "dcline", "dclinecost"):
        if key in case and np.ndim(case[key]) == 2 and np.size(case[key]) == 0:
            del case[key]
    return case
