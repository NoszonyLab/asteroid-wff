# SPDX-License-Identifier: GPL-3.0-or-later
"""Resources of an APK: resources.arsc and binary XML, only what a watch face has."""
import struct

from .report import ConversionError

STRING_POOL, TABLE, XML = 0x0001, 0x0002, 0x0003
XML_START, XML_END = 0x0102, 0x0103
PACKAGE, TYPE, TYPE_SPEC = 0x0200, 0x0201, 0x0202
REFERENCE, STRING = 0x01, 0x03
MOST_ENTRIES, MOST_TEXT = 200000, 16 * 1024 * 1024


def chunks(data, start, end):
    at = start
    while at + 8 <= end:
        kind, header, size = struct.unpack_from("<HHI", data, at)
        if size < 8 or at + size > end:
            raise ConversionError("damaged resources in the APK")
        yield kind, at, header, size
        at += size


class StringPool:
    """Strings are decoded when they are asked for: the offsets of a pool may all point to one long string."""

    def __init__(self, data, at):
        self.data, self.at = data, at
        self.count, _, self.flags, self.strings_at, _ = struct.unpack_from("<IIIII", data, at + 8)
        self.header = struct.unpack_from("<H", data, at + 2)[0]
        self.known, self.total = {}, 0

    def __getitem__(self, i):
        if i >= self.count:
            raise IndexError(i)
        if i not in self.known:
            self.known[i] = self.decode(i)
            self.total += len(self.known[i])
            if self.total > MOST_TEXT:
                raise ConversionError("too much text in the APK")
        return self.known[i]

    def decode(self, i):
        data, at, flags, strings_at, header = self.data, self.at, self.flags, self.strings_at, self.header
        p = at + strings_at + struct.unpack_from("<I", data, at + header + 4 * i)[0]
        if flags & 0x100:
            p += 2 if data[p] & 0x80 else 1
            length = data[p]
            p += 1
            if length & 0x80:
                length = (length & 0x7F) << 8 | data[p]
                p += 1
            return data[p:p + length].decode("utf-8", "replace")
        length = struct.unpack_from("<H", data, p)[0]
        p += 2
        if length & 0x8000:
            length = (length & 0x7FFF) << 16 | struct.unpack_from("<H", data, p)[0]
            p += 2
        return data[p:p + 2 * length].decode("utf-16-le", "replace")


class Table:
    """entries: {(type, name): {(language, density): value}}, value a string or ("ref", id)"""

    def __init__(self, data):
        self.entries = {}
        self.names = {}         # id: (type, name)
        self.seen = 0
        try:
            self._read(data)
        except (struct.error, IndexError):
            raise ConversionError("damaged resources in the APK") from None

    def _read(self, data):
        kind, header, size = struct.unpack_from("<HHI", data, 0)
        if kind != TABLE or size > len(data):
            raise ConversionError("resources.arsc is no resource table")
        values = None
        for kind, at, header, size in chunks(data, header, size):
            if kind == STRING_POOL and values is None:
                values = StringPool(data, at)
            elif kind == PACKAGE:
                self._package(data, at, header, size, values)

    def _package(self, data, at, header, size, values):
        package = struct.unpack_from("<I", data, at + 8)[0]
        types_at, _, keys_at = struct.unpack_from("<III", data, at + 8 + 4 + 256)
        types, keys = StringPool(data, at + types_at), StringPool(data, at + keys_at)
        for kind, t, head, size_of in chunks(data, at + header, at + size):
            if kind != TYPE:
                continue
            type_id, flags, _, count, entries_at = struct.unpack_from("<BBHII", data, t + 8)
            config = t + 20
            language = data[config + 8:config + 10].rstrip(b"\0").decode("latin-1")
            region = data[config + 10:config + 12].rstrip(b"\0").decode("latin-1")
            density = struct.unpack_from("<H", data, config + 14)[0]
            if t + head + count * (2 if flags & 0x02 and not flags & 0x01 else 4) > t + size_of:
                raise ConversionError("damaged resources in the APK")
            locale = language + (f"_{region}" if region else "")
            for i in range(count):
                if flags & 0x01:            # sparse
                    index, offset = struct.unpack_from("<HH", data, t + head + 4 * i)
                    offset *= 4
                elif flags & 0x02:          # 16 bit offsets
                    index, offset = i, struct.unpack_from("<H", data, t + head + 2 * i)[0]
                    offset = None if offset == 0xFFFF else offset * 4
                else:
                    index, offset = i, struct.unpack_from("<I", data, t + head + 4 * i)[0]
                    offset = None if offset == 0xFFFFFFFF else offset
                self.seen += 1
                if self.seen > MOST_ENTRIES:
                    raise ConversionError("too many resources in the APK")
                if offset is None:
                    continue
                p = t + entries_at + offset
                size, entry_flags = struct.unpack_from("<HH", data, p)
                if entry_flags & 0x08:      # compact
                    key, kind_of, raw = size, entry_flags >> 8, struct.unpack_from("<I", data, p + 4)[0]
                elif entry_flags & 0x01:    # a bag: styles, arrays
                    continue
                else:
                    key = struct.unpack_from("<I", data, p + 4)[0]
                    kind_of, raw = struct.unpack_from("<BI", data, p + size + 3)
                name = (types[type_id - 1], keys[key])
                self.names[package << 24 | type_id << 16 | index] = name
                value = values[raw] if kind_of == STRING else ("ref", raw) if kind_of == REFERENCE else raw
                self.entries.setdefault(name, {})[(locale, density)] = value


def binary_xml(data):
    """[(tag, {attribute: value})] of the elements; a reference is ("ref", id)"""
    out, strings = [], []
    try:
        header, size = struct.unpack_from("<HI", data, 2)
        for kind, at, head, whole in chunks(data, header, min(size, len(data))):
            if kind == STRING_POOL:
                strings = StringPool(data, at)
            elif kind == XML_START:
                p = at + head
                name, start, step, count = struct.unpack_from("<IHHH", data, p + 4)
                attributes = {}
                if step < 20 or head + start + count * step > whole:
                    raise ConversionError("damaged XML in the APK")
                for i in range(count):
                    a = p + start + i * step
                    key, raw = struct.unpack_from("<II", data, a + 4)
                    kind_of, value = struct.unpack_from("<BI", data, a + 15)
                    if kind_of == STRING:
                        value = strings[value]
                    elif kind_of == REFERENCE:
                        value = ("ref", value)
                    attributes[strings[key]] = value
                out.append((strings[name], attributes))
    except (struct.error, IndexError):
        raise ConversionError("damaged XML in the APK") from None
    return out


def is_binary_xml(data):
    return data[:4] == b"\x03\x00\x08\x00"
