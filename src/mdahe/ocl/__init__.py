"""A small, explicitly delimited OCL 2.4 subset (``OCL-H``) with an evaluator.

Accepted grammar (anything else raises :class:`OCLUnsupported`)::

    invariant  := 'context' Class 'inv' Name ':' expr
    expr       := implies
    implies    := or ('implies' or)*            -- right-assoc, as in OCL
    or         := and (('or' | 'xor') and)*
    and        := not ('and' not)*
    not        := 'not' not | cmp
    cmp        := add (('=' | '<>' | '<' | '>' | '<=' | '>=') add)?
    add        := mul (('+' | '-') mul)*
    mul        := postfix ('*' postfix)*
    postfix    := primary ('.' Name ['(' ')'] | '->' CollOp)*
    CollOp     := ('size'|'isEmpty'|'notEmpty'|'sum'|'asSet') '(' ')'
                | ('includes'|'excludes') '(' expr ')'
                | ('forAll'|'exists'|'select'|'reject'|'collect'|'one') '(' Name '|' expr ')'
    primary    := Int | 'String' | 'true' | 'false' | 'null' | 'self' | Name
                | Class '.' 'allInstances' '(' ')' | '(' expr ')'

Dot-operations: ``oclIsUndefined()`` only.  Navigation over a collection is the
implicit ``collect`` of OCL.  Navigation from ``null`` yields ``null``
(OclVoid propagation, a deliberate simplification of OCL's ``invalid``).
The evaluator is three-valued only in that sense; comparisons with null are
false except ``= null``.  Semantics are checked against independently written
Python reference predicates in ``tests/differential/test_ocl_reference.py``;
no claim of full OCL conformance is made.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from ..metamodel.model import Diagnostic, HarnessModel, Obj
from ..metamodel.spec import CLASSES, UNBOUNDED


class OCLUnsupported(Exception):
    pass


class OCLError(Exception):
    pass


_TOK = re.compile(r"\s*(?:(\d+)|('(?:[^'\\]|\\.)*')|(->|<>|<=|>=|[=<>()+\-*.,|:])|([A-Za-z_][A-Za-z0-9_]*))")
KEYWORDS = {"and", "or", "xor", "not", "implies", "true", "false", "null", "self", "context", "inv"}
COLL0 = {"size", "isEmpty", "notEmpty", "sum", "asSet"}
COLL1 = {"includes", "excludes"}
ITER = {"forAll", "exists", "select", "reject", "collect", "one"}


def tokenize(src: str) -> list[tuple[str, str]]:
    toks, pos = [], 0
    src = src.strip()
    while pos < len(src):
        m = _TOK.match(src, pos)
        if not m or m.end() == pos:
            raise OCLUnsupported(f"unexpected character at {pos}: {src[pos:pos+10]!r}")
        pos = m.end()
        num, s, op, name = m.groups()
        if num is not None:
            toks.append(("int", num))
        elif s is not None:
            toks.append(("str", s[1:-1].replace("\\'", "'")))
        elif op is not None:
            toks.append(("op", op))
        elif name is not None:
            toks.append(("kw" if name in KEYWORDS else "name", name))
    toks.append(("eof", ""))
    return toks


@dataclass
class Node:
    kind: str
    args: tuple

    def __repr__(self):
        return f"{self.kind}{self.args}"


class Parser:
    def __init__(self, src: str):
        self.t = tokenize(src)
        self.i = 0

    def peek(self, k=0):
        return self.t[self.i + k]

    def next(self):
        tok = self.t[self.i]; self.i += 1
        return tok

    def expect(self, kind, val=None):
        tok = self.next()
        if tok[0] != kind or (val is not None and tok[1] != val):
            raise OCLUnsupported(f"expected {val or kind}, got {tok[1]!r}")
        return tok

    def at(self, kind, val=None):
        tok = self.peek()
        return tok[0] == kind and (val is None or tok[1] == val)

    def parse(self) -> Node:
        e = self.implies()
        if not self.at("eof"):
            raise OCLUnsupported(f"unexpected token {self.peek()[1]!r}")
        return e

    def implies(self):
        left = self.or_()
        if self.at("kw", "implies"):
            self.next()
            return Node("implies", (left, self.implies()))
        return left

    def or_(self):
        left = self.and_()
        while self.at("kw", "or") or self.at("kw", "xor"):
            op = self.next()[1]
            left = Node(op, (left, self.and_()))
        return left

    def and_(self):
        left = self.not_()
        while self.at("kw", "and"):
            self.next()
            left = Node("and", (left, self.not_()))
        return left

    def not_(self):
        if self.at("kw", "not"):
            self.next()
            return Node("not", (self.not_(),))
        return self.cmp()

    def cmp(self):
        left = self.add()
        if self.peek()[0] == "op" and self.peek()[1] in ("=", "<>", "<", ">", "<=", ">="):
            op = self.next()[1]
            return Node("cmp", (op, left, self.add()))
        return left

    def add(self):
        left = self.mul()
        while self.peek()[0] == "op" and self.peek()[1] in ("+", "-"):
            op = self.next()[1]
            left = Node("arith", (op, left, self.mul()))
        return left

    def mul(self):
        left = self.postfix()
        while self.at("op", "*"):
            self.next()
            left = Node("arith", ("*", left, self.postfix()))
        return left

    def postfix(self):
        e = self.primary()
        while True:
            if self.at("op", "."):
                self.next()
                name = self.expect("name")[1]
                if self.at("op", "("):
                    self.next(); self.expect("op", ")")
                    if name == "oclIsUndefined":
                        e = Node("undef", (e,))
                    elif name == "allInstances":
                        if e.kind != "var":
                            raise OCLUnsupported("allInstances needs a class name")
                        e = Node("all", (e.args[0],))
                    else:
                        raise OCLUnsupported(f"operation {name}() not in OCL-H")
                else:
                    e = Node("nav", (e, name))
            elif self.at("op", "->"):
                self.next()
                op = self.expect("name")[1]
                self.expect("op", "(")
                if op in COLL0:
                    self.expect("op", ")")
                    e = Node("coll0", (op, e))
                elif op in COLL1:
                    arg = self.implies(); self.expect("op", ")")
                    e = Node("coll1", (op, e, arg))
                elif op in ITER:
                    var = self.expect("name")[1]
                    self.expect("op", "|")
                    body = self.implies(); self.expect("op", ")")
                    e = Node("iter", (op, e, var, body))
                else:
                    raise OCLUnsupported(f"collection operation {op} not in OCL-H")
            else:
                return e

    def primary(self):
        tok = self.next()
        if tok[0] == "int":
            return Node("lit", (int(tok[1]),))
        if tok[0] == "str":
            return Node("lit", (tok[1],))
        if tok == ("kw", "true"):
            return Node("lit", (True,))
        if tok == ("kw", "false"):
            return Node("lit", (False,))
        if tok == ("kw", "null"):
            return Node("lit", (None,))
        if tok == ("kw", "self"):
            return Node("var", ("self",))
        if tok[0] == "name":
            return Node("var", (tok[1],))
        if tok == ("op", "("):
            e = self.implies(); self.expect("op", ")")
            return e
        raise OCLUnsupported(f"unexpected token {tok[1]!r}")


def parse(src: str) -> Node:
    return Parser(src).parse()


class Evaluator:
    def __init__(self, model: HarnessModel):
        self.m = model

    def _nav(self, v, name):
        if v is None:
            return None
        if isinstance(v, list):
            out = []
            for x in v:
                r = self._nav(x, name)
                if isinstance(r, list):
                    out.extend(r)
                elif r is not None:
                    out.append(r)
            return out
        if not isinstance(v, Obj):
            raise OCLError(f"cannot navigate .{name} on {v!r}")
        spec = CLASSES[v.cls]
        if name in spec.attrs:
            a = spec.attrs[name]
            val = v.attrs.get(name)
            if a.upper == UNBOUNDED or a.upper > 1:
                return list(val or [])
            return val
        if name in spec.refs:
            rs = spec.refs[name]
            objs = self.m.deref(v, name)
            if rs.upper == UNBOUNDED or rs.upper > 1:
                return objs
            return objs[0] if objs else None
        raise OCLError(f"{v.cls} has no feature {name}")

    def ev(self, n: Node, env: dict):
        k, a = n.kind, n.args
        if k == "lit":
            return a[0]
        if k == "var":
            if a[0] in env:
                return env[a[0]]
            raise OCLError(f"unbound variable {a[0]}")
        if k == "all":
            if a[0] not in CLASSES:
                raise OCLError(f"unknown class {a[0]}")
            return list(self.m.all(a[0]))
        if k == "nav":
            return self._nav(self.ev(a[0], env), a[1])
        if k == "undef":
            return self.ev(a[0], env) is None
        if k == "not":
            return not self._bool(self.ev(a[0], env))
        if k == "and":
            return self._bool(self.ev(a[0], env)) and self._bool(self.ev(a[1], env))
        if k == "or":
            return self._bool(self.ev(a[0], env)) or self._bool(self.ev(a[1], env))
        if k == "xor":
            return self._bool(self.ev(a[0], env)) != self._bool(self.ev(a[1], env))
        if k == "implies":
            return (not self._bool(self.ev(a[0], env))) or self._bool(self.ev(a[1], env))
        if k == "cmp":
            op, l, r = a[0], self.ev(a[1], env), self.ev(a[2], env)
            if op == "=":
                return self._eq(l, r)
            if op == "<>":
                return not self._eq(l, r)
            if l is None or r is None:
                return False
            return {"<": l < r, ">": l > r, "<=": l <= r, ">=": l >= r}[op]
        if k == "arith":
            op, l, r = a[0], self.ev(a[1], env), self.ev(a[2], env)
            if l is None or r is None:
                return None
            return {"+": l + r, "-": l - r, "*": l * r}[op]
        if k == "coll0":
            op, c = a[0], self._coll(self.ev(a[1], env))
            if op == "size":
                return len(c)
            if op == "isEmpty":
                return len(c) == 0
            if op == "notEmpty":
                return len(c) > 0
            if op == "sum":
                return sum(x for x in c if x is not None)
            if op == "asSet":
                out = []
                for x in c:
                    if not any(self._eq(x, y) for y in out):
                        out.append(x)
                return out
        if k == "coll1":
            op, c, x = a[0], self._coll(self.ev(a[1], env)), self.ev(a[2], env)
            inc = any(self._eq(x, y) for y in c)
            return inc if op == "includes" else not inc
        if k == "iter":
            op, c, var, body = a[0], self._coll(self.ev(a[1], env)), a[2], a[3]
            vals = [(x, self.ev(body, {**env, var: x})) for x in c]
            if op == "forAll":
                return all(self._bool(v) for _, v in vals)
            if op == "exists":
                return any(self._bool(v) for _, v in vals)
            if op == "one":
                return sum(1 for _, v in vals if self._bool(v)) == 1
            if op == "select":
                return [x for x, v in vals if self._bool(v)]
            if op == "reject":
                return [x for x, v in vals if not self._bool(v)]
            if op == "collect":
                out = []
                for _, v in vals:
                    out.extend(v if isinstance(v, list) else [v])
                return out
        raise OCLError(f"cannot evaluate {k}")

    @staticmethod
    def _coll(v):
        if v is None:
            return []
        return v if isinstance(v, list) else [v]

    @staticmethod
    def _bool(v):
        if not isinstance(v, bool):
            raise OCLError(f"expected Boolean, got {v!r}")
        return v

    @staticmethod
    def _eq(l, r):
        if isinstance(l, Obj) or isinstance(r, Obj):
            return isinstance(l, Obj) and isinstance(r, Obj) and l.id == r.id
        return l == r


@dataclass
class Invariant:
    context: str
    name: str
    source: str
    ast: Node


_INV = re.compile(r"context\s+(\w+)\s+inv\s+(\w+)\s*:\s*(.*?)(?=\ncontext\s|\Z)", re.S)


def parse_invariants(text: str) -> list[Invariant]:
    text = "\n".join(l for l in text.splitlines() if not l.strip().startswith("--"))
    out = []
    for m in _INV.finditer(text):
        ctx, name, body = m.group(1), m.group(2), " ".join(m.group(3).split())
        if ctx not in CLASSES:
            raise OCLUnsupported(f"unknown context class {ctx}")
        out.append(Invariant(ctx, name, body, parse(body)))
    return out


def load_invariants(path: str | Path) -> list[Invariant]:
    return parse_invariants(Path(path).read_text())


def check_invariants(model: HarnessModel, invs: list[Invariant]) -> list[Diagnostic]:
    ev = Evaluator(model)
    diags = []
    for inv in invs:
        for o in model.all(inv.context):
            try:
                ok = ev.ev(inv.ast, {"self": o})
                if ok is not True:
                    diags.append(Diagnostic("ocl", "error", f"{inv.context}::{inv.name} violated", (o.id,)))
            except OCLError as e:
                diags.append(Diagnostic("ocl", "error", f"{inv.context}::{inv.name} evaluation error: {e}", (o.id,)))
    return diags


def evaluate(model: HarnessModel, expr: str, env: dict | None = None):
    env = dict(env or {})
    return Evaluator(model).ev(parse(expr), env)
