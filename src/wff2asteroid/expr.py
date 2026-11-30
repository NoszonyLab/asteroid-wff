# SPDX-License-Identifier: GPL-3.0-or-later
"""Expressions of the Watch Face Format: text to a tree, and the tree to JavaScript."""
import json
import re
from dataclasses import dataclass, field

TOKEN = re.compile(r"""\s*(?:
    (?P<number>\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+)
  | (?P<string>"[^"]*"|'[^']*')
  | \[(?P<source>[^\[\]]+)\]
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<op>\|\||&&|==|!=|<=|>=|[-+*/%~!|&<>?:(),])
)""", re.VERBOSE)

# Loosest first
BINARY = [("||",), ("&&",), ("|",), ("&",), ("==", "!="), ("<", "<=", ">", ">="), ("+", "-"), ("*", "/", "%")]

# name: least and most arguments
FUNCTIONS = {
    "round": (1, 1), "floor": (1, 1), "ceil": (1, 1), "fract": (1, 1), "sin": (1, 1), "cos": (1, 1),
    "tan": (1, 1), "asin": (1, 1), "acos": (1, 1), "atan": (1, 1), "abs": (1, 1), "clamp": (3, 3),
    "rand": (2, 2), "log": (1, 1), "log2": (1, 1), "log10": (1, 1), "sqrt": (1, 1), "cbrt": (1, 1),
    "exp": (1, 1), "expm1": (1, 1), "deg": (1, 1), "rad": (1, 1), "pow": (2, 2), "numberFormat": (2, 2),
    "icuText": (1, 2), "icuBestText": (1, 2), "subText": (3, 3), "textLength": (1, 1),
    "colorArgb": (4, 4), "colorRgb": (3, 3), "extractColorFromColors": (3, 3),
    "extractColorFromWeightedColors": (4, 4),
}


class ExpressionError(Exception):
    pass


@dataclass
class Expr:
    kind: str                   # number, string, source, call, unary, binary, choice, raw (JavaScript)
    value: object = None
    args: list = field(default_factory=list)

    def walk(self):
        yield self
        for a in self.args:
            yield from a.walk()

    @property
    def sources(self):
        return [e.value for e in self.walk() if e.kind == "source"]

    @property
    def functions(self):
        return [e.value for e in self.walk() if e.kind == "call"]


MOST_TOKENS, MOST_DEPTH = 1000, 50


def tokens(text):
    out, at = [], 0
    while at < len(text):
        match = TOKEN.match(text, at)
        if not match:
            if not text[at:].strip():
                break
            raise ExpressionError(f"not understood at {text[at:].strip()[:20]!r} in {text.strip()!r}")
        kind = match.lastgroup
        out.append((kind, match.group(kind)))
        at = match.end()
        if len(out) > MOST_TOKENS:
            raise ExpressionError("too long an expression")
    return out


class Parser:
    def __init__(self, text):
        self.text = text
        self.tokens = tokens(text)
        self.at = 0
        self.depth = 0

    def fail(self, what):
        raise ExpressionError(f"{what} in {self.text.strip()!r}")

    def peek(self, *ops):
        return self.at < len(self.tokens) and self.tokens[self.at][0] == "op" and self.tokens[self.at][1] in ops

    def take(self, *ops):
        if self.peek(*ops):
            self.at += 1
            return self.tokens[self.at - 1][1]
        return None

    def expect(self, op):
        if not self.take(op):
            self.fail(f"{op} expected")

    def parse(self):
        if not self.tokens:
            self.fail("nothing")
        found = self.choice()
        if self.at != len(self.tokens):
            self.fail(f"{self.tokens[self.at][1]!r} not expected")
        return found

    def choice(self):
        self.depth += 1
        if self.depth > MOST_DEPTH:
            self.fail("nested too deep")
        found = self.one_choice()
        self.depth -= 1
        return found

    def one_choice(self):
        test = self.binary(0)
        if not self.take("?"):
            return test
        yes = self.choice()
        self.expect(":")
        return Expr("choice", None, [test, yes, self.choice()])

    def binary(self, level):
        if level == len(BINARY):
            return self.unary()
        left = self.binary(level + 1)
        while True:
            op = self.take(*BINARY[level])
            if not op:
                return left
            left = Expr("binary", op, [left, self.binary(level + 1)])

    def unary(self):
        ops = []
        while (op := self.take("-", "+", "!", "~")):
            ops.append(op)
        if len(ops) > MOST_DEPTH:
            self.fail("too many signs")
        found = self.primary()
        for op in reversed(ops):
            found = Expr("unary", op, [found])
        return found

    def primary(self):
        if self.take("("):
            found = self.choice()
            self.expect(")")
            return found
        if self.at == len(self.tokens):
            self.fail("ends too early")
        kind, value = self.tokens[self.at]
        self.at += 1
        if kind == "number":
            if float(value) == float("inf"):
                self.fail("too large a number")
            return Expr("number", float(value))
        if kind == "string":
            if len(value) > 200:
                self.fail("too long a string")
            return Expr("string", value[1:-1])
        if kind == "source":
            return Expr("source", value.strip())
        if kind == "name":
            if value not in FUNCTIONS:
                self.fail(f"unknown name {value}")
            self.expect("(")
            args = []
            if not self.peek(")"):
                args.append(self.choice())
                while self.take(","):
                    args.append(self.choice())
            self.expect(")")
            least, most = FUNCTIONS[value]
            if not least <= len(args) <= most:
                self.fail(f"{value} has {len(args)} arguments")
            return Expr("call", value, args)
        self.fail(f"{value!r} not expected")


def parse(text):
    return Parser(text).parse()


def number(value):
    return str(int(value)) if value == int(value) else repr(value)


MATH = {"floor", "ceil", "abs", "sqrt", "cbrt", "exp", "expm1", "pow", "log2", "log10"}


def javascript(e, source):
    """JavaScript of the expression. source(name) gives that of a data source."""
    def js(e):
        if e.kind == "number":
            return number(e.value)
        if e.kind == "string":
            return json.dumps(e.value)
        if e.kind == "raw":
            return e.value
        if e.kind == "source":
            return source(e.value)
        if e.kind == "call":
            args = ", ".join(js(a) for a in e.args)
            if e.value in MATH:
                return f"Math.{e.value}({args})"
            if e.value == "icuBestText":
                return f"Wff.icuText({args})"
            return f"Wff.{e.value}({args})"
        if e.kind == "unary":
            return f"{e.value}{wrap(e.args[0])}"
        if e.kind == "choice":
            return f"{wrap(e.args[0])} ? {wrap(e.args[1])} : {wrap(e.args[2])}"
        # "1" == 1 holds in the format, as in JavaScript with ==
        return f"{wrap(e.args[0])} {e.value} {wrap(e.args[1])}"

    def wrap(e):
        text = js(e)
        return f"({text})" if e.kind in ("binary", "choice", "unary") else text

    return js(e)


def constant(e):
    """The number of an expression without sources, or None."""
    if e.kind == "number":
        return e.value
    if e.kind == "unary" and e.value in "+-":
        inner = constant(e.args[0])
        return None if inner is None else (-inner if e.value == "-" else inner)
    return None
