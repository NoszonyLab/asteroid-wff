# SPDX-License-Identifier: GPL-3.0-or-later
"""watchface.xml as a tree that knows its lines and what of it has been read."""
import re
import xml.parsers.expat

from .report import ConversionError

FLOAT = re.compile(r"\s*[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d{1,2})?\s*", re.ASCII)
MOST_DEPTH = 100
MOST = 4096


def to_float(text):
    """Of a plain number of a size that a face can have, else ValueError"""
    if not FLOAT.fullmatch(text) or abs(float(text)) > MOST:
        raise ValueError(text)
    return float(text)


class Node:
    def __init__(self, tag, attributes, line):
        self.tag = tag
        self.attributes = attributes
        self.line = line
        self.content = []           # text and nodes in their order
        self._read = set()
        self.visited = False

    @property
    def children(self):
        return [c for c in self.content if isinstance(c, Node)]

    @property
    def text(self):
        return "".join(c for c in self.content if isinstance(c, str))

    def all(self, *tags):
        return [c for c in self.children if c.tag in tags]

    def first(self, *tags):
        found = self.all(*tags)
        return found[0] if found else None

    def get(self, name, default=None):
        self._read.add(name)
        return self.attributes.get(name, default)

    def need(self, name):
        value = self.get(name)
        if value is None:
            raise ConversionError(f"watchface.xml:{self.line}: {self.tag} has no {name}")
        return value

    def number(self, name, default=None):
        value = self.get(name)
        if value is None:
            if default is None:
                value = self.need(name)
            else:
                return default
        try:
            return to_float(value)
        except ValueError:
            raise ConversionError(f"watchface.xml:{self.line}: {self.tag} {name}: no number: {value}") from None

    def numbers(self, name, default=()):
        value = self.get(name)
        if value is None:
            return list(default)
        try:
            return [to_float(v) for v in value.split()]
        except ValueError:
            raise ConversionError(f"watchface.xml:{self.line}: {self.tag} {name}: no numbers: {value}") from None

    def flag(self, name, default=False):
        value = self.get(name)
        return default if value is None else value.upper() == "TRUE"

    def visit(self):
        self.visited = True
        return self

    def dismiss(self):
        """Read, with all below, because an entry in the report covers it."""
        self.visited = True
        self._read.update(self.attributes)
        for child in self.children:
            child.dismiss()

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()

    @property
    def unread(self):
        return [a for a in self.attributes if a not in self._read]


def parse(data):
    parser = xml.parsers.expat.ParserCreate()
    stack, root = [], []

    def start(tag, attributes):
        node = Node(tag, attributes, parser.CurrentLineNumber)
        (stack[-1].content if stack else root).append(node)
        stack.append(node)
        if len(stack) > MOST_DEPTH:
            raise ConversionError(f"watchface.xml:{node.line}: nested too deep")

    def text(data):
        content = stack[-1].content
        if content and isinstance(content[-1], str):
            content[-1] += data
        else:
            content.append(data)

    def doctype(*_):
        raise ConversionError("watchface.xml has a document type declaration")

    parser.StartElementHandler = start
    parser.EndElementHandler = lambda tag: stack.pop()
    parser.CharacterDataHandler = text
    parser.StartDoctypeDeclHandler = doctype
    try:
        parser.Parse(data, True)
    except xml.parsers.expat.ExpatError as e:
        raise ConversionError(f"watchface.xml: {e}") from None
    return root[0]
