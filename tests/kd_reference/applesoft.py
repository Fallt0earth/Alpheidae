"""A small Applesoft BASIC interpreter - enough to RUN Jurens's listing as text.

TEST REFERENCE, NOT PRODUCT CODE.

Why it exists: `jurens_3pass.py` is a hand transcription of the listing, and
a transcription can be wrong in ways its author cannot see. This module
executes Docs/Jurens_Ballistics/Ballistics_Jurens_1984_Original.BAS
directly, with no knowledge of ballistics, so the transcription can be
checked against the listing itself (tests/test_kd_bas_verbatim.py) instead
of against its own frozen output.

What is modelled (everything the two Jurens files use):

* Tokenizer: spaces are insignificant; a reserved word is recognised
  wherever it starts, even inside what looks like a name (table order, with
  Applesoft's AT / ATN / "A TO" special case). REM swallows the rest of the
  line; strings are literal.
* Names: only the first two characters are significant; numeric scalars,
  arrays and strings are three separate name spaces. `names_seen` records
  every spelling so a test can prove no two names in the listing collide.
* Storage: every numeric variable and array slot is 0 until assigned; an
  array used without DIM gets slots 0..10; a subscript outside the DIM
  raises ?BAD SUBSCRIPT ERROR; division by zero raises ?DIVISION BY ZERO
  ERROR.
* Statements: assignment, DIM, PRINT (with TAB( ; ,), INPUT, GET, IF..THEN
  (a false IF skips the REST OF THE LINE), GOTO, GOSUB/RETURN, FOR/NEXT (the
  body always runs once; the loop variable is left one step past the
  limit), ON..GOTO/GOSUB, END, and the screen statements (HOME, VTAB, HTAB,
  INVERSE, NORMAL, ...) as no-ops.
* Expressions: OR < AND < NOT < relational < + - < * / < unary minus < ^,
  relational operators in any combination (`= <` is "<="), INT() floors,
  trig in radians.

What is NOT modelled, and how much it matters:

* Numbers are IEEE doubles, not Applesoft's 5-byte reals (32-bit mantissa),
  and SQR / ^ / SIN / COS / ATN are the C library's, not Applesoft's own
  series. `mbf32=True` rounds every arithmetic result to a 32-bit mantissa
  to gauge the first effect: it moves the listing's terminal results by
  less than 1 part in 10^8.
* PRINT formatting is approximate (enough to read the output); tests take
  values from the variables, not from the printed text.
* No real Apple II has been consulted. The check that this is nevertheless
  the program Jurens ran is external: with I = 0.01 s, auto-set "Y" and
  tolerance 0.005 m/s it prints, digit for digit, the two runs quoted from
  the NavWeaps forum in Docs/v1.7-exterior-ballistics-prompt.md.
"""

# Style exemptions for this module only: closures are built as lambdas inside
# loops (E731), BASIC names such as `I` are used as they stand (E741), and
# message strings use %-formatting (UP031).
# ruff: noqa: E731, E741, UP031

from __future__ import annotations

import math
import re
from pathlib import Path

KEYWORDS = [
    "END", "FOR", "NEXT", "DATA", "INPUT", "DEL", "DIM", "READ", "GR", "TEXT",
    "PR#", "IN#", "CALL", "PLOT", "HLIN", "VLIN", "HGR2", "HGR", "HCOLOR=",
    "HPLOT", "DRAW", "XDRAW", "HTAB", "HOME", "ROT=", "SCALE=", "SHLOAD",
    "TRACE", "NOTRACE", "NORMAL", "INVERSE", "FLASH", "COLOR=", "POP", "VTAB",
    "HIMEM:", "LOMEM:", "ONERR", "RESUME", "RECALL", "STORE", "SPEED=", "LET",
    "GOTO", "RUN", "IF", "RESTORE", "&", "GOSUB", "RETURN", "REM", "STOP",
    "ON", "WAIT", "LOAD", "SAVE", "DEF", "POKE", "PRINT", "CONT", "LIST",
    "CLEAR", "GET", "NEW", "TAB(", "TO", "FN", "SPC(", "THEN", "AT", "NOT",
    "STEP", "+", "-", "*", "/", "^", "AND", "OR", ">", "=", "<", "SGN", "INT",
    "ABS", "USR", "FRE", "SCRN(", "PDL", "POS", "SQR", "RND", "LOG", "EXP",
    "COS", "SIN", "TAN", "ATN", "PEEK", "LEN", "STR$", "VAL", "ASC", "CHR$",
    "LEFT$", "RIGHT$", "MID$",
]
_FUNCS = {"SGN", "INT", "ABS", "SQR", "LOG", "EXP", "COS", "SIN", "TAN", "ATN"}
_NOOPS = {"HOME", "NORMAL", "INVERSE", "FLASH", "TEXT"}


class BasicError(Exception):
    """An error message the Applesoft interpreter would stop the program with."""


class _BasicEnd(Exception):
    pass


def _kw_at(text: str, i: int):
    """(keyword, end_index) if an Applesoft reserved word starts at text[i]."""
    n = len(text)
    for kw in KEYWORDS:
        j = i
        ok = True
        for ch in kw:
            while j < n and text[j] == " ":
                j += 1
            if j >= n or text[j].upper() != ch:
                ok = False
                break
            j += 1
        if not ok:
            continue
        if kw == "AT":
            k = j
            while k < n and text[k] == " ":
                k += 1
            if k < n and text[k].upper() in ("N", "O"):
                continue  # ATN, or "A TO"
        return kw, j
    return None


def tokenize_line(text: str) -> list[tuple[str, object]]:
    """Tokenize the text of one program line (without its line number)."""
    toks: list[tuple[str, object]] = []
    i = 0
    n = len(text)

    def skipsp(j: int) -> int:
        while j < n and text[j] == " ":
            j += 1
        return j

    while i < n:
        c = text[i]
        if c == " ":
            i += 1
            continue
        if c == '"':
            j = text.find('"', i + 1)
            if j < 0:
                j = n
            toks.append(("STR", text[i + 1:j]))
            i = j + 1
            continue
        hit = _kw_at(text, i)
        if hit:
            kw, j = hit
            toks.append(("KW", kw))
            i = j
            if kw == "REM":
                toks.append(("REMTEXT", text[i:]))
                i = n
            continue
        if c.isalpha():
            # A name: a letter, then letters/digits - but a reserved word
            # starting at any later letter ends it (Applesoft "crunching").
            name = c.upper()
            j = i + 1
            while True:
                j = skipsp(j)
                if j >= n:
                    break
                ch = text[j]
                if not ch.isalnum():
                    break
                if ch.isalpha() and _kw_at(text, j):
                    break
                name += ch.upper()
                j += 1
            k = skipsp(j)
            if k < n and text[k] in "$%":
                name += text[k]
                j = k + 1
            toks.append(("ID", name))
            i = j
            continue
        if c.isdigit() or c == ".":
            j = i
            s = ""
            while True:
                j = skipsp(j)
                if j < n and (text[j].isdigit() or text[j] == "."):
                    s += text[j]
                    j += 1
                else:
                    break
            k = skipsp(j)
            if k < n and text[k].upper() == "E" and not _kw_at(text, k):
                # exponent: E [+|-] digits, spaces anywhere ("1.3E - 18")
                k2 = skipsp(k + 1)
                es = ""
                if k2 < n and text[k2] in "+-":
                    es = text[k2]
                    k2 = skipsp(k2 + 1)
                ds = ""
                while k2 < n and text[k2].isdigit():
                    ds += text[k2]
                    k2 = skipsp(k2 + 1)
                s += "E" + es + (ds or "0")
                j = k2
            toks.append(("NUM", float(s)))
            i = j
            continue
        toks.append(("PUNC", c))
        i += 1
    return toks


def canon(name: str) -> str:
    """The name Applesoft actually stores: first two characters (+ $ or %)."""
    suffix = ""
    if name and name[-1] in "$%":
        suffix = name[-1]
        name = name[:-1]
    return name[:2] + suffix


def round32(x: float) -> float:
    """Round to a 32-bit mantissa, the precision of an Applesoft real."""
    if x == 0.0 or not math.isfinite(x):
        return x
    m, e = math.frexp(x)
    m = round(m * 4294967296.0) / 4294967296.0
    return math.ldexp(m, e)


def fmt_num(x: float) -> str:
    """Approximately how Applesoft PRINTs a number (9 significant digits)."""
    if x == 0:
        return "0"
    ax = abs(x)
    if ax >= 999999999.2 or ax < 0.01:
        mant, exp = ("%.8E" % x).split("E")
        return "%sE%+03d" % (mant.rstrip("0").rstrip("."), int(exp))
    s = "%.9g" % x
    if "e" in s or "E" in s:
        s = "%.9f" % x
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s.startswith("0."):
        s = s[1:]
    if s.startswith("-0."):
        s = "-" + s[2:]
    return s


class Interp:
    """Compile a program text once, then `run()` it.

    `inputs` feeds INPUT statements in order, `keys` feeds GET. After the
    run, numeric scalars are in `scal`, arrays in `arrs`, strings in `strs`
    (all keyed by the two-character canonical name) and printed lines in
    `out`. `line_hook(interp, line_number)` is called each time execution
    enters a line at its first statement.
    """

    def __init__(self, source: str, inputs=None, keys=None, mbf32: bool = False,
                 max_statements: int = 400_000_000, line_hook=None):
        self.scal: dict[str, float] = {}
        self.strs: dict[str, str] = {}
        self.arrs: dict[str, list[float]] = {}
        self.inputs = list(inputs or [])
        self.keys = list(keys or [])
        self.R = round32 if mbf32 else (lambda x: x)
        self.out: list[str] = []
        self.cur = ""
        self.gosub: list[tuple[int, int, int]] = []
        self.fors: list[tuple[str, float, float, int, int]] = []
        self.max_statements = max_statements
        self.nstatements = 0
        self.line_hook = line_hook
        self.names_seen: dict[str, set[str]] = {}
        self.raw: dict[int, str] = {}
        self.toks: dict[int, list] = {}
        for raw in source.splitlines():
            raw = raw.rstrip("\r\n")
            if not raw.strip():
                continue
            m = re.match(r"\s*(\d+)\s?(.*)$", raw)
            if not m:
                raise BasicError("no line number: %r" % raw)
            ln = int(m.group(1))
            if ln in self.raw:
                raise BasicError("duplicate line %d" % ln)
            self.raw[ln] = m.group(2)
            self.toks[ln] = tokenize_line(m.group(2))
        self.order = sorted(self.raw)
        self.index = {ln: i for i, ln in enumerate(self.order)}
        self.code = [
            [self._compile_stmt(st, ln) for st in self._split(self.toks[ln])]
            for ln in self.order
        ]

    @staticmethod
    def _split(toks):
        stmts = [[]]
        for t in toks:
            if t == ("PUNC", ":"):
                stmts.append([])
            else:
                stmts[-1].append(t)
        return stmts

    def _note(self, name: str, kind: str = "") -> str:
        self.names_seen.setdefault(canon(name) + kind, set()).add(name + kind)
        return canon(name)

    # ---- expressions: each _xxx returns (closure, next_position) ----------

    def _expr(self, toks, pos):
        return self._or(toks, pos)

    def _or(self, toks, pos):
        f, pos = self._and(toks, pos)
        while pos < len(toks) and toks[pos] == ("KW", "OR"):
            g, pos = self._and(toks, pos + 1)
            f = (lambda f=f, g=g: 1.0 if (f() != 0) | (g() != 0) else 0.0)
        return f, pos

    def _and(self, toks, pos):
        f, pos = self._not(toks, pos)
        while pos < len(toks) and toks[pos] == ("KW", "AND"):
            g, pos = self._not(toks, pos + 1)
            f = (lambda f=f, g=g: 1.0 if (f() != 0) & (g() != 0) else 0.0)
        return f, pos

    def _not(self, toks, pos):
        if pos < len(toks) and toks[pos] == ("KW", "NOT"):
            f, pos = self._not(toks, pos + 1)
            return (lambda f=f: 1.0 if f() == 0 else 0.0), pos
        return self._rel(toks, pos)

    def _rel(self, toks, pos):
        f, pos = self._add(toks, pos)
        while pos < len(toks) and toks[pos][0] == "KW" and toks[pos][1] in ("<", "=", ">"):
            ops = set()
            while pos < len(toks) and toks[pos][0] == "KW" and toks[pos][1] in ("<", "=", ">"):
                ops.add(toks[pos][1])
                pos += 1
            g, pos = self._add(toks, pos)
            lt, eq, gt = "<" in ops, "=" in ops, ">" in ops

            def rel(f=f, g=g, lt=lt, eq=eq, gt=gt):
                a = f()
                b = g()
                return 1.0 if ((lt and a < b) or (eq and a == b) or (gt and a > b)) else 0.0
            f = rel
        return f, pos

    def _add(self, toks, pos):
        R = self.R
        f, pos = self._mul(toks, pos)
        while pos < len(toks) and toks[pos] in (("KW", "+"), ("KW", "-")):
            op = toks[pos][1]
            g, pos = self._mul(toks, pos + 1)
            if op == "+":
                def add(f=f, g=g):
                    a = f()
                    b = g()
                    return a + b if isinstance(a, str) else R(a + b)
                f = add
            else:
                f = (lambda f=f, g=g: R(f() - g()))
        return f, pos

    def _mul(self, toks, pos):
        R = self.R
        f, pos = self._neg(toks, pos)
        while pos < len(toks) and toks[pos] in (("KW", "*"), ("KW", "/")):
            op = toks[pos][1]
            g, pos = self._neg(toks, pos + 1)
            if op == "*":
                f = (lambda f=f, g=g: R(f() * g()))
            else:
                def div(f=f, g=g):
                    a = f()
                    b = g()
                    if b == 0:
                        raise BasicError("?DIVISION BY ZERO ERROR")
                    return R(a / b)
                f = div
        return f, pos

    def _neg(self, toks, pos):
        # unary minus binds tighter than * /, looser than ^
        if pos < len(toks) and toks[pos] == ("KW", "-"):
            f, pos = self._neg(toks, pos + 1)
            return (lambda f=f: -f()), pos
        if pos < len(toks) and toks[pos] == ("KW", "+"):
            return self._neg(toks, pos + 1)
        return self._pow(toks, pos)

    def _pow(self, toks, pos):
        f, pos = self._atom(toks, pos)
        while pos < len(toks) and toks[pos] == ("KW", "^"):
            p2 = pos + 1
            sign = 1.0
            signed = False
            while p2 < len(toks) and toks[p2] in (("KW", "-"), ("KW", "+")):
                signed = True
                if toks[p2][1] == "-":
                    sign = -sign
                p2 += 1
            if signed:
                # "10 ^ - X": the sign's operand is everything that binds
                # tighter than unary minus, i.e. a whole ^-chain
                g0, pos = self._pow(toks, p2)
                g = (lambda g0=g0, sign=sign: sign * g0())
            else:
                g, pos = self._atom(toks, p2)
            f = (lambda f=f, g=g: self._power(f(), g()))
        return f, pos

    def _power(self, b, e):
        if e == 0:
            return 1.0
        if b == 0:
            if e < 0:
                raise BasicError("?DIVISION BY ZERO ERROR")
            return 0.0
        if b < 0:
            if e != math.floor(e):
                raise BasicError("?ILLEGAL QUANTITY ERROR")
            r = math.pow(-b, e)
            return self.R(-r if int(e) % 2 else r)
        return self.R(math.pow(b, e))

    def _atom(self, toks, pos):
        R = self.R
        if pos >= len(toks):
            raise BasicError("?SYNTAX ERROR (expression ends early)")
        kind, val = toks[pos]
        if kind == "NUM":
            v = R(val)
            return (lambda v=v: v), pos + 1
        if kind == "STR":
            return (lambda v=val: v), pos + 1
        if kind == "PUNC" and val == "(":
            f, pos = self._expr(toks, pos + 1)
            if pos >= len(toks) or toks[pos] != ("PUNC", ")"):
                raise BasicError("?SYNTAX ERROR (parenthesis)")
            return f, pos + 1
        if kind == "KW" and val in _FUNCS:
            if toks[pos + 1] != ("PUNC", "("):
                raise BasicError("?SYNTAX ERROR (function)")
            a, pos = self._expr(toks, pos + 2)
            if toks[pos] != ("PUNC", ")"):
                raise BasicError("?SYNTAX ERROR (function parenthesis)")
            pos += 1

            def sqr(x):
                if x < 0:
                    raise BasicError("?ILLEGAL QUANTITY ERROR")
                return math.sqrt(x)
            fn = {
                "SGN": lambda x: float((x > 0) - (x < 0)),
                "INT": lambda x: float(math.floor(x)),
                "ABS": abs, "SQR": sqr, "LOG": math.log, "EXP": math.exp,
                "COS": math.cos, "SIN": math.sin, "TAN": math.tan, "ATN": math.atan,
            }[val]
            return (lambda a=a, fn=fn: R(fn(a()))), pos
        if kind == "ID":
            if pos + 1 < len(toks) and toks[pos + 1] == ("PUNC", "("):
                idx, p2 = self._expr(toks, pos + 2)
                if toks[p2] != ("PUNC", ")"):
                    raise BasicError("?SYNTAX ERROR (subscript)")
                key = self._note(val, "(")
                arrs = self.arrs

                def aref(idx=idx, key=key, name=val):
                    a = arrs.get(key)
                    if a is None:
                        a = arrs[key] = [0.0] * 11  # used without DIM: slots 0..10
                    i = math.floor(idx())
                    if i < 0 or i >= len(a):
                        raise BasicError(
                            "?BAD SUBSCRIPT ERROR %s(%d), DIM %d" % (name, i, len(a) - 1))
                    return a[i]
                return aref, p2 + 1
            key = self._note(val)
            if key.endswith("$"):
                strs = self.strs
                return (lambda key=key: strs.get(key, "")), pos + 1
            scal = self.scal
            return (lambda key=key: scal.get(key, 0.0)), pos + 1
        raise BasicError("?SYNTAX ERROR at %r" % (toks[pos],))

    # ---- statements: each compiles to fn(li, si) -> None | ("SKIP",) | ("JUMP", li, si)

    def _emit(self, s):
        self.cur += s

    def _newline(self):
        self.out.append(self.cur)
        self.cur = ""

    def _goto(self, target, ln):
        if target not in self.index:
            raise BasicError(
                "?UNDEF'D STATEMENT ERROR (line %d, from line %d)" % (target, ln))
        return ("JUMP", self.index[target], 0)

    def _compile_stmt(self, st, ln):
        R = self.R
        if not st:
            return lambda li, si: None
        kind, val = st[0]
        if kind == "KW" and val == "LET":
            st = st[1:]
            kind, val = st[0]
        if kind == "KW":
            if val == "REM":
                return lambda li, si: ("SKIP",)
            if val in _NOOPS:
                if len(st) != 1:
                    raise BasicError("?SYNTAX ERROR line %d" % ln)
                return lambda li, si: None
            if val in ("VTAB", "HTAB"):
                _f, pos = self._expr(st, 1)
                if pos != len(st):
                    raise BasicError("?SYNTAX ERROR line %d" % ln)
                return lambda li, si: None
            if val == "END":
                def end(li, si):
                    raise _BasicEnd()
                return end
            if val == "DIM":
                items = []
                pos = 1
                while pos < len(st):
                    name = st[pos][1]
                    if st[pos + 1] != ("PUNC", "("):
                        raise BasicError("?SYNTAX ERROR line %d" % ln)
                    n, pos = self._expr(st, pos + 2)
                    if st[pos] != ("PUNC", ")"):
                        raise BasicError("?SYNTAX ERROR line %d" % ln)
                    pos += 1
                    items.append((self._note(name, "("), name, n))
                    if pos < len(st) and st[pos] == ("PUNC", ","):
                        pos += 1

                def dim(li, si):
                    for key, name, n in items:
                        if key in self.arrs:
                            raise BasicError("?REDIM'D ARRAY ERROR %s" % name)
                        self.arrs[key] = [0.0] * (int(n()) + 1)
                return dim
            if val == "PRINT":
                parts = []
                pos = 1
                while pos < len(st):
                    t = st[pos]
                    if t == ("PUNC", ";"):
                        parts.append(("SEMI", None))
                        pos += 1
                    elif t == ("PUNC", ","):
                        parts.append(("COMMA", None))
                        pos += 1
                    elif t == ("KW", "TAB("):
                        n, pos = self._expr(st, pos + 1)
                        if st[pos] != ("PUNC", ")"):
                            raise BasicError("?SYNTAX ERROR line %d" % ln)
                        pos += 1
                        parts.append(("TAB", n))
                    else:
                        f, pos = self._expr(st, pos)
                        parts.append(("EXPR", f))

                def prt(li, si):
                    newline = True
                    for k, f in parts:
                        if k == "SEMI":
                            newline = False
                        elif k == "COMMA":
                            self._emit("\t")
                            newline = False
                        elif k == "TAB":
                            col = int(f()) - 1
                            if len(self.cur) < col:
                                self._emit(" " * (col - len(self.cur)))
                            newline = True
                        else:
                            v = f()
                            self._emit(v if isinstance(v, str) else fmt_num(v))
                            newline = True
                    if newline:
                        self._newline()
                return prt
            if val == "INPUT":
                pos = 1
                prompt = "?"
                if st[pos][0] == "STR":
                    prompt = st[pos][1]
                    pos += 1
                    if st[pos] != ("PUNC", ";"):
                        raise BasicError("?SYNTAX ERROR line %d" % ln)
                    pos += 1
                name = st[pos][1]
                if pos + 1 != len(st):
                    raise BasicError("?SYNTAX ERROR line %d" % ln)
                key = self._note(name)

                def inp(li, si):
                    if not self.inputs:
                        raise BasicError("out of INPUT data at line %d" % ln)
                    v = self.inputs.pop(0)
                    self._emit(prompt + str(v))
                    self._newline()
                    if key.endswith("$"):
                        self.strs[key] = str(v)
                    else:
                        self.scal[key] = R(float(v))
                return inp
            if val == "GET":
                key = self._note(st[1][1])

                def get(li, si):
                    if not self.keys:
                        raise BasicError("out of GET keys at line %d" % ln)
                    self.strs[key] = self.keys.pop(0)
                return get
            if val == "GOTO":
                target = int(st[1][1])
                return lambda li, si: self._goto(target, ln)
            if val == "GOSUB":
                target = int(st[1][1])

                def gosub(li, si):
                    self.gosub.append((li, si + 1, len(self.fors)))
                    return self._goto(target, ln)
                return gosub
            if val == "RETURN":
                def ret(li, si):
                    if not self.gosub:
                        raise BasicError("?RETURN WITHOUT GOSUB ERROR")
                    rli, rsi, nfor = self.gosub.pop()
                    del self.fors[nfor:]  # FOR frames opened inside the subroutine die
                    return ("JUMP", rli, rsi)
                return ret
            if val == "IF":
                tp = None
                for k, t in enumerate(st):
                    if t in (("KW", "THEN"), ("KW", "GOTO")):
                        tp = k
                        break
                if tp is None:
                    raise BasicError("?SYNTAX ERROR (IF without THEN) line %d" % ln)
                cond, p = self._expr(st[:tp], 1)
                if p != tp:
                    raise BasicError("?SYNTAX ERROR (IF condition) line %d" % ln)
                rest = st[tp + 1:]
                if st[tp] == ("KW", "GOTO") or (len(rest) == 1 and rest[0][0] == "NUM"):
                    target = int(rest[0][1])

                    def if_goto(li, si):
                        if cond() == 0:
                            return ("SKIP",)   # ... the rest of the LINE
                        return self._goto(target, ln)
                    return if_goto
                inner = self._compile_stmt(rest, ln)

                def if_then(li, si):
                    if cond() == 0:
                        return ("SKIP",)       # ... the rest of the LINE
                    return inner(li, si)
                return if_then
            if val == "FOR":
                name = st[1][1]
                if st[2] != ("KW", "="):
                    raise BasicError("?SYNTAX ERROR line %d" % ln)
                a, pos = self._expr(st, 3)
                if st[pos] != ("KW", "TO"):
                    raise BasicError("?SYNTAX ERROR line %d" % ln)
                b, pos = self._expr(st, pos + 1)
                step = (lambda: 1.0)
                if pos < len(st) and st[pos] == ("KW", "STEP"):
                    step, pos = self._expr(st, pos + 1)
                if pos != len(st):
                    raise BasicError("?SYNTAX ERROR line %d" % ln)
                key = self._note(name)

                def for_(li, si):
                    self.scal[key] = R(a())
                    lim = b()
                    stp = step()
                    base = self.gosub[-1][2] if self.gosub else 0
                    # a FOR on a variable already looping (at this GOSUB
                    # level) discards that frame and everything above it
                    for k in range(base, len(self.fors)):
                        if self.fors[k][0] == key:
                            del self.fors[k:]
                            break
                    self.fors.append((key, lim, stp, li, si + 1))
                return for_
            if val == "NEXT":
                key = self._note(st[1][1]) if len(st) > 1 else None

                def next_(li, si):
                    base = self.gosub[-1][2] if self.gosub else 0
                    if key is not None:
                        while len(self.fors) > base and self.fors[-1][0] != key:
                            self.fors.pop()
                    if len(self.fors) <= base:
                        raise BasicError("?NEXT WITHOUT FOR ERROR line %d" % ln)
                    k, lim, stp, fli, fsi = self.fors[-1]
                    v = R(self.scal.get(k, 0.0) + stp)
                    self.scal[k] = v   # left one step past the limit on exit
                    if (v > lim) if stp >= 0 else (v < lim):
                        self.fors.pop()
                        return None
                    return ("JUMP", fli, fsi)
                return next_
            if val == "ON":
                tp = None
                for k, t in enumerate(st):
                    if t in (("KW", "GOTO"), ("KW", "GOSUB")):
                        tp = k
                        break
                if tp is None:
                    raise BasicError("?SYNTAX ERROR line %d" % ln)
                x, _ = self._expr(st[:tp], 1)
                targets = [int(t[1]) for t in st[tp + 1:] if t[0] == "NUM"]
                is_gosub = st[tp][1] == "GOSUB"

                def on_(li, si):
                    k = math.floor(x())
                    if 1 <= k <= len(targets):
                        if is_gosub:
                            self.gosub.append((li, si + 1, len(self.fors)))
                        return self._goto(targets[k - 1], ln)
                    return None
                return on_
            raise BasicError("statement %r at line %d is not supported" % (val, ln))
        if kind == "ID":
            name = val
            if len(st) > 1 and st[1] == ("PUNC", "("):
                idx, pos = self._expr(st, 2)
                if st[pos] != ("PUNC", ")") or st[pos + 1] != ("KW", "="):
                    raise BasicError("?SYNTAX ERROR line %d" % ln)
                f, pos = self._expr(st, pos + 2)
                if pos != len(st):
                    raise BasicError("?SYNTAX ERROR (trailing text) line %d" % ln)
                key = self._note(name, "(")
                arrs = self.arrs

                def aset(li, si):
                    a = arrs.get(key)
                    if a is None:
                        a = arrs[key] = [0.0] * 11
                    i = math.floor(idx())
                    if i < 0 or i >= len(a):
                        raise BasicError(
                            "?BAD SUBSCRIPT ERROR %s(%d), DIM %d" % (name, i, len(a) - 1))
                    a[i] = R(float(f()))
                return aset
            if len(st) < 3 or st[1] != ("KW", "="):
                raise BasicError("?SYNTAX ERROR line %d: %r" % (ln, st))
            f, pos = self._expr(st, 2)
            if pos != len(st):
                raise BasicError("?SYNTAX ERROR (trailing text) line %d" % ln)
            key = self._note(name)
            if key.endswith("$"):
                def sset(li, si):
                    self.strs[key] = f()
                return sset
            scal = self.scal

            def vset(li, si):
                scal[key] = R(float(f()))
            return vset
        raise BasicError("cannot compile %r at line %d" % (st, ln))

    # ---- execution ---------------------------------------------------------

    def run(self, start: int | None = None) -> Interp:
        """Run from the first line (or from BASIC line `start`) to END.

        Variables persist between calls, so a program can be run in pieces.
        A BasicError propagates to the caller with the state left as it was.
        """
        li = 0 if start is None else self.index[start]
        si = 0
        code = self.code
        nlines = len(code)
        hook = self.line_hook
        try:
            while li < nlines:
                stmts = code[li]
                ns = len(stmts)
                jumped = False
                if hook is not None and si == 0:
                    hook(self, self.order[li])
                while si < ns:
                    self.nstatements += 1
                    res = stmts[si](li, si)
                    if res is None:
                        si += 1
                        continue
                    if res[0] == "SKIP":
                        break
                    li, si = res[1], res[2]
                    jumped = True
                    break
                if self.nstatements > self.max_statements:
                    raise BasicError("statement limit exceeded (runaway program?)")
                if not jumped:
                    li += 1
                    si = 0
        except _BasicEnd:
            pass
        if self.cur:
            self._newline()
        return self


# ----- Running Jurens's listing ---------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[2]
ORIGINAL_BAS = (
    REPO_ROOT / "Docs" / "Jurens_Ballistics" / "Ballistics_Jurens_1984_Original.BAS"
)


def read_listing(path: Path = ORIGINAL_BAS) -> str:
    return path.read_text(encoding="latin-1")


def listing_with_table(table_fragment: str | None, path: Path = ORIGINAL_BAS) -> str:
    """The listing's text, optionally with its drag table swapped.

    `table_fragment` is BASIC text whose line numbers lie in 131-209; it
    replaces the listing's lines 140-200 (the KD8 M()/K() assignments) and
    nothing else. This is the article's own instruction for using another
    drag function (p. 61). The file on disk is never modified.
    """
    text = read_listing(path)
    if table_fragment is None:
        return text
    kept = []
    for raw in text.splitlines():
        m = re.match(r"\s*(\d+)", raw)
        if m and 131 <= int(m.group(1)) <= 209:
            continue
        kept.append(raw)
    for raw in table_fragment.splitlines():
        m = re.match(r"\s*(\d+)", raw)
        if not m:
            continue
        if not 131 <= int(m.group(1)) <= 209:
            raise ValueError("table fragment line outside 131-209: %r" % raw)
        kept.append(raw)
    return "\n".join(kept)


def run_listing(*, VO, LD, DS, M, FF, I, PW, AD=1.0, AO=0.0, IC="N", ET=None,
                table_fragment: str | None = None, mbf32: bool = False,
                line_hook=None) -> Interp:
    """Run the 1984 listing once, answering its prompts in order.

    BAS:120 GET A$, 250-480 the INPUT prompts (VO, LD, DS, M, FF, I, IC$,
    ET only when IC$ = "Y", AD, AO, PW), 650 GET PP$ ("G" to go). Returns the
    interpreter after END; the terminal results are scalars RL, SL, AL, TL
    (BAS:1870-1960) and the printed text is in `.out`. A BasicError (e.g.
    ?BAD SUBSCRIPT ERROR) propagates.
    """
    inputs = [VO, LD, DS, M, FF, I, IC]
    if IC == "Y":
        if ET is None:
            raise ValueError("the listing asks for ET when IC$ = \"Y\" (BAS:390)")
        inputs.append(ET)
    inputs += [AD, AO, PW]
    it = Interp(listing_with_table(table_fragment), inputs=inputs,
                keys=["X", "G"], mbf32=mbf32, line_hook=line_hook)
    return it.run()
