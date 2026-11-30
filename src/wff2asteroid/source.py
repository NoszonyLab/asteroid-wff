# SPDX-License-Identifier: GPL-3.0-or-later
"""The input: a source project or an APK, as one set of resources."""
import pathlib
import re
import xml.etree.ElementTree as ET
import zipfile

from . import apk
from .report import ConversionError

ANDROID = "{http://schemas.android.com/apk/res/android}"
IMAGES = (".png", ".webp", ".jpg", ".jpeg", ".gif")
DENSITIES = {"ldpi": 120, "mdpi": 160, "hdpi": 240, "xhdpi": 320, "xxhdpi": 480, "xxxhdpi": 640, "nodpi": 0xFFFF,
             "anydpi": 0xFFFE}
MAX_FILE, MAX_ALL = 32 * 1024 * 1024, 128 * 1024 * 1024


class Face:
    def __init__(self):
        self.xml = b""
        self.images = {}        # name: (extension, bytes)
        self.fonts = {}         # name: bytes
        self.strings = {}       # name: {language: text}, "" for the default
        self.label = ""
        self.package = ""
        self.preview = ""

    def text(self, name):
        return self.strings.get(name, {}).get("")


def better(density, than):
    """Pictures of no density are meant as they are; else the largest."""
    rank = lambda d: 10000 if d == 0xFFFF else d
    return than is None or rank(density) > rank(than)


def unescape(text):
    text = text.strip()
    if len(text) > 1 and text[0] == text[-1] == '"':
        text = text[1:-1]
    return re.sub(r"\\(u[0-9a-fA-F]{4}|.)", lambda m: chr(int(m[1][1:], 16)) if m[1][0] == "u" and len(m[1]) == 5
                  else {"n": "\n", "t": "\t"}.get(m[1], m[1]), text)


def language_of(qualifiers):
    for i, q in enumerate(qualifiers):
        if q.startswith("b+"):
            return "_".join(q[2:].split("+")[:2])
        if re.fullmatch(r"[a-z]{2,3}", q) and q not in ("car",):
            region = qualifiers[i + 1] if i + 1 < len(qualifiers) else ""
            return q + (f"_{region[1:]}" if re.fullmatch(r"r[A-Z]{2}", region) else "")
    return ""


def load(path):
    path = pathlib.Path(path)
    if path.is_dir():
        return from_project(path)
    if path.is_file() and zipfile.is_zipfile(path):
        return from_apk(path)
    raise ConversionError(f"{path} is neither a project nor an APK")


def from_project(path):
    candidates = [p for p in (path / "src/main", path / "watchface/src/main", path / "app/src/main", path)
                  if (p / "res/raw/watchface.xml").is_file()]
    if not candidates:
        raise ConversionError(f"no res/raw/watchface.xml in {path}")
    main, face = candidates[0], Face()
    face.xml = (main / "res/raw/watchface.xml").read_bytes()
    chosen = {}
    for directory in sorted((main / "res").iterdir()):
        kind, *qualifiers = directory.name.split("-")
        density = next((DENSITIES[q] for q in qualifiers if q in DENSITIES), 160)
        if not directory.is_dir():
            continue
        for file in sorted(directory.iterdir()):
            if file.stat().st_size > MAX_FILE:
                raise ConversionError(f"{file} is too large")
            if kind in ("drawable", "mipmap") and better(density, chosen.get(file.stem)):
                chosen[file.stem] = density
                face.images[file.stem] = (file.suffix.lower(), file.read_bytes())
            elif kind == "font" and file.suffix.lower() in (".ttf", ".otf"):
                face.fonts[file.stem] = file.read_bytes()
            elif kind == "values" and file.suffix == ".xml":
                language = language_of(qualifiers)
                if any(q not in DENSITIES and not language_of([q]) and not re.fullmatch(r"r[A-Z]{2}", q) for q in qualifiers):
                    continue
                for node in xml_root(file).iter("string"):
                    face.strings.setdefault(node.get("name"), {})[language] = unescape("".join(node.itertext()))
    info = main / "res/xml/watch_face_info.xml"
    if info.is_file():
        node = xml_root(info).find("Preview")
        if node is not None:
            face.preview = node.get("value", "").split("/")[-1]
    manifest = main / "AndroidManifest.xml"
    if manifest.is_file():
        root = xml_root(manifest)
        face.package = root.get("package", "")
        application = root.find("application")
        label = application.get(ANDROID + "label", "") if application is not None else ""
        face.label = face.text(label[8:]) or "" if label.startswith("@string/") else label
    return face


def xml_root(file):
    data = file.read_bytes()
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise ConversionError(f"{file} has a document type declaration")
    try:
        return ET.fromstring(data)
    except ET.ParseError as e:
        raise ConversionError(f"{file}: {e}") from None


def from_apk(path):
    face = Face()
    with zipfile.ZipFile(path) as z:
        total = 0

        def read(name):
            nonlocal total
            try:
                info = z.getinfo(name)
            except KeyError:
                raise ConversionError(f"the APK has no {name}") from None
            if info.file_size > MAX_FILE:
                raise ConversionError(f"{name} in the APK is too large")
            total += info.file_size
            if total > MAX_ALL:
                raise ConversionError("the APK is too large")
            return z.read(name)

        table = apk.Table(read("resources.arsc"))
        raw = table.entries.get(("raw", "watchface"))
        if not raw:
            raise ConversionError("the APK has no raw/watchface: no watch face of the Watch Face Format")

        def resolve(value):
            for _ in range(8):
                if not isinstance(value, tuple):
                    return value
                found = table.entries.get(table.names.get(value[1]), {})
                value = next(iter(sorted(found.items(), key=lambda i: i[0][0] != "")), (None, None))[1]
            return None

        face.xml = read(next(iter(raw.values())))
        if apk.is_binary_xml(face.xml):
            raise ConversionError("raw/watchface is binary XML")
        for (kind, name), values in table.entries.items():
            if kind in ("drawable", "mipmap"):
                best = None
                for (_, density), value in values.items():
                    value = resolve(value)
                    if isinstance(value, str) and better(density or 160, best):
                        best = density or 160
                        face.images[name] = (pathlib.PurePosixPath(value).suffix.lower(), read(value))
            elif kind == "font":
                value = resolve(next(iter(values.values())))
                if isinstance(value, str) and value.lower().endswith((".ttf", ".otf")):
                    face.fonts[name] = read(value)
            elif kind == "string":
                for (language, _), value in values.items():
                    value = resolve(value)
                    if isinstance(value, str):
                        face.strings.setdefault(name, {})[language] = value
            elif kind == "xml" and name == "watch_face_info":
                for tag, attributes in apk.binary_xml(read(next(iter(values.values())))):
                    value = attributes.get("value")
                    if tag == "Preview" and isinstance(value, tuple):
                        face.preview = table.names.get(value[1], ("", ""))[1]
        for tag, attributes in apk.binary_xml(read("AndroidManifest.xml")):
            if tag == "manifest":
                face.package = str(attributes.get("package", ""))
            elif tag == "application":
                label = attributes.get("label", "")
                face.label = resolve(label) if isinstance(label, tuple) else str(label)
    return face
