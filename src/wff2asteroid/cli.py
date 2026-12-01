# SPDX-License-Identifier: GPL-3.0-or-later
import argparse
import pathlib
import re
import sys
import zipfile
import zlib

from . import __version__, emit, package, preview, source
from .report import ConversionError, Report


def arguments():
    p = argparse.ArgumentParser(prog="wff2asteroid", description="Convert a face of the Watch Face Format to AsteroidOS.")
    p.add_argument("input", help="source project or APK")
    p.add_argument("-o", "--output", default="out", help="directory for the result (default: out)")
    p.add_argument("--name", help="file name of the face (default: from its label)")
    p.add_argument("--set", action="append", default=[], metavar="ID=VALUE",
                   help="default of a configuration, or of a complication slot (slot0=battery)")
    p.add_argument("--background", choices=("wallpaper", "own"), help="default of the background (default: the wallpaper, if that of the face is plain)")
    p.add_argument("--require-ambient-offload", action="store_true", help="fail without an ambient.json")
    p.add_argument("--ipk", action="store_true", help="also build a package")
    p.add_argument("--package-version", default="1.0", metavar="VERSION")
    p.add_argument("--license", default="unknown", help="licence of the face, for the package")
    p.add_argument("--allow-missing", action="store_true", help="convert although something is refused, without it")
    p.add_argument("--font-rights", action="store_true", help="the fonts may be passed on, whatever they say")
    p.add_argument("--preview", metavar="IMAGE", help="picture for the preview (default: that of the face)")
    p.add_argument("--version", action="version", version=__version__)
    return p.parse_args()


def run(args):
    face = source.load(args.input)
    name = args.name or package.slug(face.label, face.package or pathlib.Path(args.input).stem)
    if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
        raise ConversionError(f"{name}: a name has small letters, digits and hyphens, and starts with a letter")
    defaults = {}
    for pair in args.set:
        key, equals, value = pair.partition("=")
        if not equals:
            raise ConversionError(f"--set {pair}: ID=VALUE")
        defaults[key] = value
    report = Report()
    emitter = emit.Emitter(face, name, report, defaults, args.font_rights, args.background)
    files = emitter.emit()
    for entry in report.entries:
        print(entry, file=sys.stderr)
    if report.refusals and not args.allow_missing:
        raise ConversionError(f"{len(report.refusals)} refused, see above (--allow-missing goes on without them)")
    if args.require_ambient_offload and emitter.ambient_reason:
        raise ConversionError(f"no ambient.json: {emitter.ambient_reason}")
    image = pathlib.Path(args.preview).read_bytes() if args.preview else face.images.get(face.preview, ("", None))[1]
    tree = package.layout(name, files, preview.sizes(name, image) if image else {})
    root = package.write(args.output, name, tree)
    print(root)
    if args.ipk:
        file = pathlib.Path(args.output) / package.ipk_name(name, args.package_version)
        file.write_bytes(package.ipk(name, tree, args.package_version, face.label or name, args.license))
        print(file)


def main():
    sys.setrecursionlimit(10000)
    try:
        run(arguments())
    except (ConversionError, OSError, zipfile.BadZipFile, zlib.error, RuntimeError) as e:
        print(f"wff2asteroid: {e}", file=sys.stderr)
        return 1
    return 0
