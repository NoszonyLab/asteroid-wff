# SPDX-License-Identifier: GPL-3.0-or-later
"""The directory and the ipk of a converted face."""
import gzip
import io
import os
import pathlib
import re
import shutil
import tarfile
import time

PIECES = pathlib.Path(__file__).parent / "qml"
SYSTEM = "usr/share/asteroid-launcher"
# Of the launcher, at the time of writing
STOCK = re.compile(r"\d{3}-")


def slug(label, package=""):
    def plain(text):
        return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60].strip("-")
    name = plain(label) or plain(package) or "face"
    return "face-" + name if STOCK.match(name) or name[0].isdigit() else name


def layout(name, files, previews):
    """{path below asteroid-launcher/: bytes}"""
    out = {}
    for path, data in files.items():
        out[f"watchfaces/{path}" if path == f"{name}.qml" else f"watchfaces/{name}/{path}"] = data
    for piece in sorted(PIECES.iterdir()):
        if piece.suffix == ".frag" or not piece.is_file():
            continue
        out[f"watchfaces/{name}/{piece.name}"] = piece.read_bytes()
    for path, data in previews.items():
        out[f"watchfaces-preview/{path}"] = data
    return out


def write(directory, name, tree):
    """As in unofficial-watchfaces: <name>/usr/share/asteroid-launcher/..."""
    root = pathlib.Path(directory) / name
    if root.exists():
        if not (root / SYSTEM).is_dir():
            raise FileExistsError(f"{root} is there and no face")
        shutil.rmtree(root)
    for path, data in tree.items():
        file = root / SYSTEM / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
    return root


def now():
    """The QML cache of Qt and the previews of the launcher go by the time of a file: each conversion has its own"""
    return int(os.environ.get("SOURCE_DATE_EPOCH") or time.time())


def _tar(entries, when):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.GNU_FORMAT) as tar:
        directories = set()
        for path, data in entries:
            parts = path.split("/")[:-1]
            for i in range(len(parts)):
                directory = "./" + "/".join(parts[:i + 1])
                if directory not in directories:
                    directories.add(directory)
                    info = tarfile.TarInfo(directory + "/")
                    info.type, info.mode, info.mtime = tarfile.DIRTYPE, 0o755, when
                    info.uname = info.gname = "root"
                    tar.addfile(info)
            info = tarfile.TarInfo("./" + path)
            info.size, info.mode, info.mtime = len(data), 0o644, when
            info.uname = info.gname = "root"
            tar.addfile(info, io.BytesIO(data))
    return gzip.compress(raw.getvalue(), mtime=0)


def _ar(members):
    out = io.BytesIO()
    out.write(b"!<arch>\n")
    for name, data in members:
        out.write(f"{name:<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n".encode())
        out.write(data + (b"\n" if len(data) % 2 else b""))
    return out.getvalue()


def field(text):
    """Of a control file: one line"""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())[:200]


def ipk(name, tree, version, label, licence, when=None):
    when = now() if when is None else when
    control = "\n".join([
        f"Package: asteroid-watchface-{name}", f"Version: {field(version)}", f"Description: Watch face {field(label)}", "Section: x11",
        "Priority: optional", "Maintainer: wff2asteroid", f"License: {field(licence)}", "Architecture: all", "OE: wff2asteroid",
        f"Installed-Size: {sum(map(len, tree.values()))}", ""])
    entries = [(f"{SYSTEM}/{path}", data) for path, data in sorted(tree.items())]
    return _ar([("debian-binary", b"2.0\n"), ("control.tar.gz", _tar([("control", control.encode())], when)),
                ("data.tar.gz", _tar(entries, when))])


def ipk_name(name, version):
    return f"asteroid-watchface-{name}_{version}_all.ipk"
