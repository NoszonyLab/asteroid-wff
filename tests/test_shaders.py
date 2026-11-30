# SPDX-License-Identifier: GPL-3.0-or-later
"""The shaders against the one of Qt they are linked with, and faces whose shaders do not work."""
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

from PIL import Image, ImageChops

import facekit
import test_render
from facekit import part, watchface
from test_render import polar, render
from wff2asteroid import package

QSB = os.environ.get("QSB") or shutil.which("qsb") or "/usr/lib64/qt6/bin/qsb"
QML = package.PIECES
OFF = {"conf": {"/org/asteroidos/wff2asteroid/shaders": "off"}}


def dump(file):
    return subprocess.run([QSB, "-d", file], capture_output=True, text=True, check=True).stdout


def versions(file):
    return set(re.findall(r"^Shader \d+: GLSL (.+) \[Standard\]$", dump(file), re.M))


def source(file, version):
    text = dump(file)
    at = re.search(rf"^Shader \d+: GLSL {re.escape(version)} \[Standard\]$(.*?)^\*{{4,}}", text, re.M | re.S)
    return at[1]


class Versions(unittest.TestCase):
    def test_the_same_as_the_vertex_shader_of_qt(self):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run([os.environ["WFF_GLES"], "--dump", t], check=True, capture_output=True)
            wanted = versions(f"{t}/shadereffect.vert.qsb")
        self.assertIn("100 es", wanted)
        files = sorted(QML.glob("*.qsb"))
        self.assertEqual([f.name for f in files], ["arc-gradient.frag.qsb", "arc.frag.qsb", "tint.frag.qsb"])
        for f in files:
            self.assertEqual(versions(f), wanted, f.name)

    def test_what_is_compiled_is_what_is_written(self):
        with tempfile.TemporaryDirectory() as t:
            directory = pathlib.Path(t) / "src/wff2asteroid/qml"
            directory.mkdir(parents=True)
            for f in QML.glob("*.frag"):
                shutil.copy(f, directory)
            (pathlib.Path(t) / "tools").mkdir()
            script = shutil.copy(QML.parents[2] / "tools/shaders.sh", f"{t}/tools")
            subprocess.run([script], check=True, env={**os.environ, "QSB": QSB})
            for f in QML.glob("*.qsb"):
                self.assertEqual(source(f, "100 es"), source(directory / f.name, "100 es"), f.name)

    def test_nothing_that_a_small_gpu_lacks(self):
        for f in QML.glob("*.qsb"):
            text = source(f, "100 es")
            for word in ("#extension", "dFdx", "dFdy", "fwidth", "for (", "while (", "textureLod"):
                self.assertNotIn(word, text, f.name)
            members = re.search(r"struct buf\s*\{(.*?)\}", text, re.S)[1].strip().splitlines()
            vectors = sum(4 if m.strip().startswith("mat4") else 1 for m in members)
            # 16 is the least that OpenGL ES 2 may have, 224 that of OpenGL ES 3; a gradient needs more than the former
            self.assertLessEqual(vectors, 24 if "gradient" in f.name else 16, f.name)
            self.assertEqual(len(re.findall(r"^varying ", text, re.M)), 1, f.name)


class WithoutShaders(test_render.Shapes):
    """All the shapes again, as Shape"""

    def picture(self, scene, head="", state=None, **kw):
        return super().picture(scene, head, {**OFF, **(state or {})}, **kw)

    def test_tint_of_a_group(self):
        p = self.picture('<Group name="g" x="0" y="0" width="450" height="450" tintColor="#ff0000">'
                         + part('<Rectangle x="0" y="0" width="100" height="100"><Fill color="#ffffff"/></Rectangle>') + "</Group>")
        self.at(p, (50, 50), "#ff0000")


class InOldOpenGLES(test_render.Shapes):
    """All the shapes again, in OpenGL ES 2"""

    def setUp(self):
        os.environ["WFF_GLES_VERSION"] = "2 0"

    def tearDown(self):
        del os.environ["WFF_GLES_VERSION"]


ARCS = (part("""<Arc centerX="225" centerY="225" width="400" height="400" startAngle="20" endAngle="20"><Stroke color="#ff0000" thickness="20" cap="ROUND"/>
                <Transform target="endAngle" value="20 + [SECOND] * 2"/></Arc>
                <Arc centerX="225" centerY="225" width="300" height="300" startAngle="100" endAngle="260"><Stroke color="#ffffff" thickness="20" cap="ROUND">
                <SweepGradient centerX="225" centerY="225" startAngle="100" endAngle="260" colors="#00ff00 #ffff00 #0000ff" positions="0 0.5 1"/></Stroke></Arc>
                <Arc centerX="225" centerY="225" width="200" height="200" startAngle="0" endAngle="200"><Stroke color="#00ffff" thickness="20"
                dashIntervals="10 10"/></Arc>""")
        + '<Group name="g" x="0" y="0" width="450" height="450" tintColor="#ff8000">'
        + part('<Rectangle x="0" y="0" width="50" height="50"><Fill color="#ffffff"/></Rectangle>') + "</Group>")


class Fallback(unittest.TestCase):
    def test_both_ways_look_the_same(self):
        (shaders, shapes), said, _ = render(watchface(ARCS), [{"time": "2026-11-30T12:00:40"}, {"time": "2026-11-30T12:00:40", **OFF}])
        self.assertEqual(said, [])
        self.alike(shaders, shapes)

    def alike(self, a, b):
        # Edges may differ, areas may not
        difference = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 64 else 0)
        changed = sum(1 for v in difference.tobytes() if v) / (450 * 450)
        self.assertLess(changed, 0.004)

    def test_arcs_of_every_kind(self):
        sweep = ('<SweepGradient centerX="225" centerY="225" startAngle="{}" endAngle="{}" colors="{}" positions="{}"/>')
        for start, end, stroke, inner in (
                (0, 352, 'thickness="30" cap="SQUARE"', ""), (0, 355, 'thickness="20" cap="ROUND"', ""), (0, 359, 'thickness="4" cap="BUTT"', ""),
                (0, 360, 'thickness="20" cap="ROUND"', ""), (-100, 30, 'thickness="20" cap="ROUND"', ""), (300, 500, 'thickness="20"', ""),
                (0, 300, 'thickness="20" cap="ROUND" dashIntervals="0 30"', ""), (0, 300, 'thickness="20" cap="ROUND" dashIntervals="20 10"', ""),
                (0, 300, 'thickness="20" cap="SQUARE" dashIntervals="20 10"', ""), (0, 300, 'thickness="20" dashIntervals="30 20" dashPhase="-23"', ""),
                (0, 300, 'thickness="20" dashIntervals="30 20" dashPhase="13"', ""), (0, 300, 'thickness="20" dashIntervals="30 20" dashPhase="999"', ""),
                (0, 360, 'thickness="20"', sweep.format(0, 360, "#ff0000 #ff0000 #0000ff #0000ff", "0 0.5 0.5 1")),
                (0, 360, 'thickness="20"', sweep.format(0, 360, "#ff0000 #00ff00 #0000ff #ffff00 #ff00ff #00ffff #ffffff #000000",
                                                        "0 0.1 0.2 0.4 0.5 0.7 0.9 1")),
                (40, 300, 'thickness="20" cap="ROUND"', sweep.format(40, 300, "#ff0000 #00ff00 #0000ff", "0.3 0.4 0.8")),
                (40, 300, 'thickness="20"', sweep.format(90, 180, "#ff0000 #00ff00", "0 1"))):
            with self.subTest((start, end, stroke, inner)):
                xml = watchface(part(f'<Arc centerX="225" centerY="225" width="300" height="300" startAngle="{start}" endAngle="{end}">'
                                     f'<Stroke color="#ff0000" {stroke}>{inner}</Stroke></Arc>'))
                (a, b), said, _ = render(xml, [{}, OFF])
                self.assertEqual(said, [])
                self.alike(a, b)

    def broken(self, spoil, **environment):
        """Pictures of the arcs after spoil(directory of the pieces)"""
        files, _ = facekit.convert(watchface(ARCS))
        with tempfile.TemporaryDirectory() as t:
            root = package.write(t, "test", package.layout("test", files, {})) / package.SYSTEM / "watchfaces"
            spoil(root / "test")
            pathlib.Path(t, "s.json").write_text(json.dumps([{"name": "a", "time": "2026-11-30T12:00:40"}]))
            done = subprocess.run([test_render.HERE / "render.sh", root / "test.qml", f"{t}/s.json", f"{t}/out"], capture_output=True, text=True,
                                  env={**os.environ, **environment})
            p = Image.open(f"{t}/out/a.png").convert("RGB")
            p.load()
            return p, done.stdout + done.stderr

    def test_shaders_that_do_not_link(self):
        (good,), _, _ = render(watchface(ARCS), [{"time": "2026-11-30T12:00:40", **OFF}])

        def spoil(directory):
            # As in the first version: the newest for OpenGL ES 3 in one of the two only
            for name, *defines in (("arc",), ("arc-gradient", "-DGRADIENT=1"), ("tint",)):
                written = QML / f"{name.split('-')[0]}.frag"
                subprocess.run([QSB, "--glsl", "100 es,120,150,300 es", *defines, "-o", directory / f"{name}.frag.qsb", written], check=True)
        p, log = self.broken(spoil)
        self.assertIn("Failed to link shader program", log)
        self.assertIn("wff: the shaders do not work here", log)
        # Tried for the check, not for every frame and arc
        self.assertLess(log.count("Failed to link"), 40)
        self.alike(p, good)

    def test_one_that_does_not_link_is_enough(self):
        (good,), _, _ = render(watchface(ARCS), [{"time": "2026-11-30T12:00:40", **OFF}])

        def spoil(directory):
            subprocess.run([QSB, "--glsl", "100 es,120,150,300 es", "-o", directory / "tint.frag.qsb", QML / "tint.frag"], check=True)
        p, log = self.broken(spoil)
        self.assertIn("wff: the shaders do not work here", log)
        self.alike(p, good)

    def test_a_look_that_was_too_early(self):
        def spoil(directory):
            file = directory / "WffShaderCheck.qml"
            text = file.read_text()
            file.write_text(text.replace("if (!samples.grabToImage(", "console.info('look', root.tries); if (root.tries < 2 || !samples.grabToImage(")
                            .replace("property bool passed: result === 1 && !off", "property bool passed: result === 1 && !off\n    onPassedChanged: console.info('passed')"))
        _, log = self.broken(spoil)
        self.assertIn("qml: passed", log)
        self.assertNotIn("do not work", log)

    def test_a_screen_with_two_pixels_for_one(self):
        def spoil(directory):
            file = directory / "WffShaderCheck.qml"
            file.write_text(file.read_text().replace("property bool passed: result === 1 && !off", "property bool passed: result === 1 && !off\n"
                                                     "    onPassedChanged: console.info('passed')"))
        _, log = self.broken(spoil, QT_SCALE_FACTOR="2")
        self.assertIn("qml: passed", log)

    def test_shaders_that_are_not_there(self):
        (good,), _, _ = render(watchface(ARCS), [{"time": "2026-11-30T12:00:40", **OFF}])
        p, log = self.broken(lambda d: [f.unlink() for f in d.glob("*.qsb")])
        self.assertIn("wff: the shaders do not work here", log)
        self.alike(p, good)

    def test_shaders_are_used_where_they_work(self):
        # Otherwise everything above says nothing about them
        files, _ = facekit.convert(watchface(ARCS))
        with tempfile.TemporaryDirectory() as t:
            root = package.write(t, "test", package.layout("test", files, {})) / package.SYSTEM / "watchfaces"
            file = root / "test/WffArc.qml"
            text = file.read_text()
            self.assertIn("WffArcShape { arc: root }", text)
            file.write_text(text.replace("ShaderEffect {", "ShaderEffect {\n            Component.onCompleted: console.info('a shader')"))
            pathlib.Path(t, "s.json").write_text(json.dumps([{"name": "a", "time": "2026-11-30T12:00:40"}]))
            done = subprocess.run([test_render.HERE / "render.sh", root / "test.qml", f"{t}/s.json", f"{t}/out"], capture_output=True, text=True)
            # Two of the check, three of the face
            self.assertGreaterEqual(done.stdout.count("a shader"), 5, done.stdout)



if __name__ == "__main__":
    unittest.main()
