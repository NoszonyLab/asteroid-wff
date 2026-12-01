# SPDX-License-Identifier: GPL-3.0-or-later
"""What the conversion has to say about a face: nothing is dropped without an entry here."""
from dataclasses import dataclass


class ConversionError(Exception):
    """The input cannot be converted at all."""


@dataclass(frozen=True)
class Entry:
    kind: str       # "approximated", "refused", "unused", "note"
    line: int       # of watchface.xml, 0 for none
    message: str

    def __str__(self):
        where = f"watchface.xml:{self.line}: " if self.line else ""
        return f"{where}{self.kind}: {self.message}"


class Report:
    def __init__(self):
        self._entries = {}

    def _add(self, kind, line, message):
        # A face says the same thing many times: once with the first line and a count
        key = (kind, message)
        first, count = self._entries.get(key, (line, 0))
        self._entries[key] = (first, count + 1)

    def approximated(self, line, message):
        self._add("approximated", line, message)

    def refused(self, line, message):
        self._add("refused", line, message)

    def unused(self, line, message):
        self._add("unused", line, message)

    def note(self, line, message):
        self._add("note", line, message)

    @property
    def entries(self):
        order = {"refused": 0, "approximated": 1, "unused": 2, "note": 3}
        found = [Entry(kind, line, message + (f" ({count} times)" if count > 1 else ""))
                 for (kind, message), (line, count) in self._entries.items()]
        return sorted(found, key=lambda e: (order[e.kind], e.line))

    @property
    def refusals(self):
        return [e for e in self.entries if e.kind == "refused"]
