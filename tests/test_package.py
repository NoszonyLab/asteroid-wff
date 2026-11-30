# SPDX-License-Identifier: GPL-3.0-or-later
import io
import pathlib
import subprocess
import sys
import tarfile
import tempfile
import unittest

import facekit
import faces
from wff2asteroid import apk, fonts, package, preview, source
from wff2asteroid.report import ConversionError

HERE = pathlib.Path(__file__).parent


def tree(name="test"):
    files, _ = facekit.convert(faces.CONFIGURATIONS)
    return package.layout(name, files, preview.sizes(name, facekit.picture(450, 450, "#ff0000")))


def remove(root, name):
    """What WatchfaceHelper::removeWatchface() of asteroid-settings removes"""
    (root / "watchfaces" / f"{name}.qml").unlink()
    for directory in ("watchfaces/" + name, "watchfaces-img/" + name):
        for path in sorted((root / directory).rglob("*"), reverse=True):
            path.rmdir() if path.is_dir() else path.unlink()
        if (root / directory).exists():
            (root / directory).rmdir()
    for size in (p for p in (root / "watchfaces-preview").iterdir() if p.is_dir()):
        for suffix in (".webp", ".png"):
            (size / (name + suffix)).unlink(missing_ok=True)


class Directory(unittest.TestCase):
    def test_removal_in_the_settings_leaves_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            root = package.write(t, "test", tree()) / package.SYSTEM
            remove(root, "test")
            left = [str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()]
            self.assertEqual(left, [])

    def test_a_second_conversion_replaces_the_first(self):
        with tempfile.TemporaryDirectory() as t:
            root = package.write(t, "test", tree())
            (root / package.SYSTEM / "watchfaces/test/old").write_text("x")
            package.write(t, "test", tree())
            self.assertFalse((root / package.SYSTEM / "watchfaces/test/old").exists())

    def test_nothing_else_is_replaced(self):
        with tempfile.TemporaryDirectory() as t:
            (pathlib.Path(t) / "test").mkdir()
            (pathlib.Path(t) / "test/precious").write_text("x")
            with self.assertRaises(FileExistsError):
                package.write(t, "test", tree())

    def test_only_one_qml_file_is_a_face(self):
        top = [p for p in tree() if p.startswith("watchfaces/") and p.count("/") == 1]
        self.assertEqual(top, ["watchfaces/test.qml"])

    def test_previews_are_small_enough_for_the_phone(self):
        noise = facekit.Image.effect_noise((450, 450), 100)
        out = io.BytesIO()
        noise.save(out, "PNG")
        for data in preview.sizes("x", out.getvalue()).values():
            self.assertLessEqual(len(data), preview.MOST)

    def test_the_pieces_bring_their_licence(self):
        self.assertIn("watchfaces/test/LICENSE", tree())
        for path, data in tree().items():
            if path.startswith("watchfaces/test/") and path.endswith((".qml", ".js")):
                self.assertIn(b"SPDX-License-Identifier: BSD-3-Clause", data, path)

    def test_settings_find_the_page(self):
        # The pattern of WatchfaceQmlProbe::hasSettings()
        self.assertRegex(tree()["watchfaces/test.qml"].decode(), r"(?m)^\s*(?:readonly\s+)?property\s+\w+\s+settingsPage\b")


class Ipk(unittest.TestCase):
    def test_members(self):
        data = package.ipk("test", tree(), "1.2", "Test", "MIT", 1800000000)
        self.assertEqual(data, package.ipk("test", tree(), "1.2", "Test", "MIT", 1800000000))
        with tempfile.TemporaryDirectory() as t:
            file = pathlib.Path(t) / "x.ipk"
            file.write_bytes(data)
            names = subprocess.run(["ar", "t", file], capture_output=True, text=True, check=True).stdout.split()
            self.assertEqual(names, ["debian-binary", "control.tar.gz", "data.tar.gz"])
            subprocess.run(["ar", "x", file], cwd=t, check=True)
            control = tarfile.open(f"{t}/control.tar.gz").extractfile("./control").read().decode()
            self.assertIn("Package: asteroid-watchface-test\nVersion: 1.2\n", control)
            self.assertNotIn("\n\n", control)
            with tarfile.open(f"{t}/data.tar.gz") as tar:
                members = tar.getmembers()
            self.assertIn("./usr/share/asteroid-launcher/watchfaces/test.qml", [m.name for m in members])
            self.assertTrue(all(m.uid == 0 and m.mode in (0o644, 0o755) and m.mtime == 1800000000 for m in members))

    def test_slug(self):
        self.assertEqual(package.slug("Modular 24h"), "modular-24h")
        self.assertEqual(package.slug("000 Ünder"), "face-000-nder")
        self.assertEqual(package.slug("../../etc"), "etc")


class Fonts(unittest.TestCase):
    def test_subset_under_another_name(self):
        data = fonts.convert(facekit.font(), "face box", set("0123"))
        f = fonts.TTFont(io.BytesIO(data))
        self.assertEqual(set(map(chr, f.getBestCmap())), set("0123"))
        self.assertEqual(f["name"].getBestFamilyName(), "face box")
        self.assertIn("Open Font License", fonts.licence(f))
        self.assertEqual((f["hhea"].ascent, f["hhea"].descent), (800, -200))

    def test_licence(self):
        self.assertTrue(fonts.is_free(facekit.font()))
        self.assertFalse(fonts.is_free(facekit.font("All rights reserved.")))
        _, entries = facekit.convert(faces.CLOCKS, fonts={"box": facekit.font("All rights reserved.")})
        self.assertTrue([e for e in entries if e.kind == "refused" and "font box" in e.message])


class Apk(unittest.TestCase):
    def test_same_as_the_project(self):
        a, b = source.load(HERE / "project"), source.load(HERE / "project.apk")
        self.assertEqual((a.xml, a.label, a.package, a.preview), (b.xml, b.label, b.package, b.preview))
        self.assertEqual(a.strings, b.strings)
        self.assertEqual(set(a.images), set(b.images))
        self.assertEqual(a.strings["greeting"], {"": "Hello", "pl": "Cześć"})

    def test_damaged(self):
        for data in (b"", b"\x02\x00\x0c\x00\xff\xff\x00\x00", b"\x02\x00\x0c\x00" + b"\xff" * 64):
            with self.subTest(data), self.assertRaises(ConversionError):
                apk.Table(data)

    def test_no_document_types(self):
        with self.assertRaises(ConversionError):
            facekit.convert('<!DOCTYPE a [<!ENTITY b "c">]><WatchFace width="1" height="1"/>')


class CommandLine(unittest.TestCase):
    def run_tool(self, *args):
        return subprocess.run([sys.executable, "-m", "wff2asteroid", *map(str, args)], capture_output=True, text=True)

    def test_project_and_apk(self):
        with tempfile.TemporaryDirectory() as t:
            for what in ("project", "project.apk"):
                done = self.run_tool(HERE / what, "-o", pathlib.Path(t) / what, "--ipk")
                self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(len(list(pathlib.Path(t).rglob("*.ipk"))), 2)

    def test_refusals_stop_it(self):
        with tempfile.TemporaryDirectory() as t:
            project = pathlib.Path(t) / "p/res/raw"
            project.mkdir(parents=True)
            (project / "watchface.xml").write_text(facekit.watchface("<Glitter/>"))
            done = self.run_tool(project.parent.parent, "-o", f"{t}/out")
            self.assertEqual(done.returncode, 1)
            self.assertIn("watchface.xml:1: refused: Glitter", done.stderr)
            self.assertFalse(pathlib.Path(f"{t}/out").exists())
            done = self.run_tool(project.parent.parent, "-o", f"{t}/out", "--allow-missing")
            self.assertEqual(done.returncode, 0)
            self.assertIn("refused: Glitter", done.stderr)

    def test_names_and_defaults(self):
        for args in (("--name", "../x"), ("--name", "Up"), ("--set", "nothing=1"), ("--set", "x")):
            with self.subTest(args):
                self.assertEqual(self.run_tool(HERE / "project", "-o", "/nonexistent", *args).returncode, 1)


if __name__ == "__main__":
    unittest.main()
