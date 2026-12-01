# SPDX-License-Identifier: GPL-3.0-or-later
"""Pictures of converted faces, rendered in software, against the geometry they were made with."""
import json
import math
import os
import pathlib
import subprocess
import tempfile
import unittest

from PIL import Image

import facekit
import faces
from facekit import part, watchface
from wff2asteroid import package

HERE = pathlib.Path(__file__).parent
NOON = "2026-11-30T12:00:00"


def render(xml, states, defaults=None, allow=(), **attributes):
    """Pictures of the states, and what Qt said"""
    files, entries = facekit.convert(xml, defaults, **attributes)
    refused = [str(e) for e in entries if e.kind == "refused" and not any(a in e.message for a in allow)]
    assert not refused, refused
    with tempfile.TemporaryDirectory() as t:
        root = package.write(t, "test", package.layout("test", files, {})) / package.SYSTEM
        states = [{"name": str(i), "time": NOON, **s} for i, s in enumerate(states)]
        pathlib.Path(t, "states.json").write_text(json.dumps(states))
        done = subprocess.run([HERE / "render.sh", root / "watchfaces/test.qml", f"{t}/states.json", f"{t}/out"],
                              capture_output=True, text=True, timeout=300)
        # xvfb-run puts both into one
        log = done.stdout + done.stderr
        said = [line for line in log.splitlines() if line.strip() and not line.startswith(("qml: area", "gles:"))]
        pictures = [Image.open(f"{t}/out/{i}.png").convert("RGB") for i in range(len(states))]
        for p in pictures:
            p.load()
        return pictures, said, log


def polar(angle, radius, cx=225, cy=225):
    return cx + radius * math.sin(math.radians(angle)), cy - radius * math.cos(math.radians(angle))


class Rendered(unittest.TestCase):
    def picture(self, scene, head="", state=None, **kw):
        (p,), said, _ = render(watchface(scene, head), [state or {}], **kw)
        self.assertEqual(said, [])
        return p

    def at(self, picture, where, color, tolerance=12):
        x, y = (int(v) for v in where)
        wanted = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
        found = picture.getpixel((x, y))
        self.assertTrue(all(abs(a - b) <= tolerance for a, b in zip(found, wanted)), f"{(x, y)}: {found}, not {wanted}")


class Shapes(Rendered):
    def test_fills(self):
        p = self.picture(part("""
            <Rectangle x="50" y="60" width="100" height="80"><Fill color="#ff0000"/></Rectangle>
            <Ellipse x="200" y="60" width="80" height="80"><Fill color="#00ff00"/></Ellipse>
            <RoundRectangle x="300" y="60" width="80" height="80" cornerRadiusX="30" cornerRadiusY="30"><Fill color="#0000ff"/></RoundRectangle>
            <Ellipse x="100" y="200" width="200" height="50"><Fill color="#ffff00"/></Ellipse>"""))
        for where, color in (((52, 62), "#ff0000"), ((147, 137), "#ff0000"), ((152, 100), "#000000"), ((240, 100), "#00ff00"),
                             ((203, 63), "#000000"), ((340, 62), "#0000ff"), ((303, 63), "#000000"), ((200, 202), "#ffff00"),
                             ((104, 225), "#ffff00"), ((110, 205), "#000000")):
            self.at(p, where, color)

    def test_caps(self):
        for cap, outside in (("BUTT", "#000000"), ("ROUND", "#ff0000"), ("SQUARE", "#ff0000")):
            with self.subTest(cap):
                p = self.picture(part(f"""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="0" endAngle="90">
                    <Stroke color="#ff0000" thickness="30" cap="{cap}"/></Arc>"""))
                self.at(p, polar(45, 150), "#ff0000")
                self.at(p, polar(45, 163), "#ff0000")
                self.at(p, polar(45, 168), "#000000")
                self.at(p, polar(135, 150), "#000000")
                self.at(p, polar(-4, 150), outside)
                self.at(p, polar(94, 150), outside)
                # The corner tells a square from a round end
                self.at(p, polar(-4.5, 162), "#ff0000" if cap == "SQUARE" else "#000000")
                self.at(p, polar(-9, 150), "#000000")

    def test_whole_circle_and_nothing(self):
        p = self.picture(part("""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="0" endAngle="360">
            <Stroke color="#ff0000" thickness="20"/></Arc>
            <Arc centerX="225" centerY="225" width="100" height="100" startAngle="30" endAngle="30"><Stroke color="#00ff00" thickness="20" cap="ROUND"/></Arc>"""))
        for angle in (0, 1, 90, 180, 270, 359):
            self.at(p, polar(angle, 150), "#ff0000")
        self.at(p, polar(30, 50), "#000000")

    def test_across_the_top(self):
        p = self.picture(part("""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="300" endAngle="420">
            <Stroke color="#ff0000" thickness="20"/></Arc>"""))
        for angle, color in ((-58, "#ff0000"), (0, "#ff0000"), (58, "#ff0000"), (63, "#000000"), (-63, "#000000"), (180, "#000000")):
            self.at(p, polar(angle, 150), color)

    def test_counter_clockwise(self):
        p = self.picture(part("""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="90" endAngle="0" direction="COUNTER_CLOCKWISE">
            <Stroke color="#ff0000" thickness="20"/></Arc>"""))
        self.at(p, polar(45, 150), "#ff0000")
        self.at(p, polar(180, 150), "#000000")

    def test_dashes(self):
        length = 2 * math.pi * 150
        dash = length / 36
        p = self.picture(part(f"""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="0" endAngle="180">
            <Stroke color="#ff0000" thickness="20" dashIntervals="{dash} {dash}"/></Arc>"""))
        for i in range(18):
            self.at(p, polar(10 * i + 5, 150), "#ff0000" if i % 2 == 0 else "#000000")

    def test_sweep_gradient(self):
        p = self.picture(part("""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="90" endAngle="270">
            <Stroke color="#ffffff" thickness="20"><SweepGradient centerX="225" centerY="225" startAngle="90" endAngle="270"
            colors="#ff0000 #00ff00 #0000ff" positions="0 0.5 1"/></Stroke></Arc>"""))
        for angle, color in ((91, "#ff0000"), (135, "#808000"), (180, "#00ff00"), (225, "#008080"), (269, "#0000ff")):
            self.at(p, polar(angle, 150), color)

    def test_linear_and_radial_gradient(self):
        p = self.picture(part("""<Rectangle x="0" y="100" width="200" height="50"><Fill color="#ffffff"><LinearGradient startX="0" startY="100"
            endX="200" endY="100" colors="#ff0000 #0000ff" positions="0 1"/></Fill></Rectangle>
            <Ellipse x="250" y="250" width="100" height="100"><Fill color="#ffffff"><RadialGradient centerX="300" centerY="300" radius="50"
            colors="#ff0000 #0000ff" positions="0 1"/></Fill></Ellipse>"""))
        for where, color in (((3, 125), "#fc0003"), ((100, 125), "#800080"), ((197, 125), "#0300fc"), ((300, 300), "#ff0000"),
                             ((345, 300), "#1a00e5")):
            self.at(p, where, color, 20)

    def test_weighted_stroke(self):
        p = self.picture(part("""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="0" endAngle="180">
            <WeightedStroke colors="#ff0000 #00ff00" weights="1 2" thickness="20"/></Arc>"""))
        for angle, color in ((30, "#ff0000"), (58, "#ff0000"), (62, "#00ff00"), (178, "#00ff00")):
            self.at(p, polar(angle, 150), color)

    def test_line_and_strokes(self):
        p = self.picture(part("""<Line startX="50" startY="100" endX="150" endY="100"><Stroke color="#ff0000" thickness="10"/></Line>
            <Rectangle x="200" y="200" width="100" height="100"><Stroke color="#00ff00" thickness="10"/></Rectangle>"""))
        for where, color in (((100, 96), "#ff0000"), ((100, 103), "#ff0000"), ((100, 107), "#000000"), ((46, 100), "#000000"),
                             ((250, 197), "#00ff00"), ((250, 203), "#00ff00"), ((250, 250), "#000000")):
            self.at(p, where, color)

    def test_place_pivot_angle_scale_alpha(self):
        red = '<Rectangle x="0" y="0" width="100" height="20"><Fill color="#ff0000"/></Rectangle>'
        p = self.picture(part(red, x=100, y=100, width=100, height=20, angle=90)
                         + part(red, x=200, y=300, width=100, height=20, pivotX=0, pivotY=0, scaleX=1.5, alpha=128))
        for where, color in (((150, 62), "#ff0000"), ((150, 158), "#ff0000"), ((110, 110), "#000000"), ((345, 310), "#800000"),
                             ((355, 310), "#000000")):
            self.at(p, where, color)

    def test_group_moves_and_turns_its_children(self):
        p = self.picture('<Group name="g" x="100" y="100" width="200" height="200" angle="180">'
                         + part('<Rectangle x="0" y="0" width="20" height="20"><Fill color="#ff0000"/></Rectangle>', width=200, height=200) + "</Group>")
        self.at(p, (290, 290), "#ff0000")
        self.at(p, (110, 110), "#000000")

    def test_mask(self):
        p = self.picture('<Group name="g" x="0" y="0" width="450" height="450">'
                         + part('<Rectangle x="0" y="0" width="450" height="450"><Fill color="#ff0000"/></Rectangle>')
                         + part('<Ellipse x="125" y="125" width="200" height="200"><Fill color="#ffffff"/></Ellipse>', renderMode="MASK") + "</Group>")
        self.at(p, (225, 225), "#ff0000")
        self.at(p, (20, 225), "#000000")


    def test_more_gradients(self):
        for colors, positions, wanted in (
                ("#ff0000 #ff0000 #0000ff #0000ff", "0 0.5 0.5 1", ((45, "#ff0000"), (170, "#ff0000"), (190, "#0000ff"), (315, "#0000ff"))),
                ("#ff0000 #00ff00 #0000ff #ffff00 #ff00ff #00ffff #ffffff #808080 #ff8000", "0 0.125 0.25 0.375 0.5 0.625 0.75 0.875 1",
                 ((45, "#00ff00"), (90, "#0000ff"), (180, "#ff00ff"), (270, "#ffffff")))):
            p = self.picture(part(f"""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="0" endAngle="360">
                <Stroke color="#ffffff" thickness="20"><SweepGradient centerX="225" centerY="225" startAngle="0" endAngle="360"
                colors="{colors}" positions="{positions}"/></Stroke></Arc>"""))
            for angle, color in wanted:
                self.at(p, polar(angle, 150), color, 20)

    def test_gradient_that_moves(self):
        p = self.picture(part("""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="0" endAngle="180">
            <Stroke color="#ffffff" thickness="20"><SweepGradient centerX="225" centerY="225" startAngle="0" endAngle="90" colors="#ff0000 #0000ff"
            positions="0 1"><Transform target="endAngle" value="[SECOND] * 2"/></SweepGradient></Stroke></Arc>"""), state={"time": "2026-11-30T12:00:50"})
        for angle, color in ((2, "#fa0005"), (50, "#800080"), (99, "#0300fc"), (150, "#0000ff")):
            self.at(p, polar(angle, 150), color, 20)

    def test_gradient_beyond_a_round_end_is_the_last_colour(self):
        p = self.picture(part("""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="90" endAngle="180">
            <Stroke color="#ffffff" thickness="30" cap="ROUND"><SweepGradient centerX="225" centerY="225" startAngle="90" endAngle="180"
            colors="#ff0000 #0000ff" positions="0 1"/></Stroke></Arc>"""))
        self.at(p, polar(86, 150), "#0000ff", 20)
        self.at(p, polar(94, 150), "#f4000b", 24)

    def test_nearly_whole(self):
        for start, end, cap, inside, outside in ((0, 352, "SQUARE", (0, 90, 180, 270, 356), ()), (0, 355, "ROUND", (0, 90, 180, 270), ()),
                                                 (0, 340, "BUTT", (1, 180, 339), (345, 355)), (-100, 30, "ROUND", (-100, -30, 29), (60, 180)),
                                                 (300, 500, "BUTT", (301, 360, 499), (270, 150))):
            p = self.picture(part(f"""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="{start}" endAngle="{end}">
                <Stroke color="#ff0000" thickness="24" cap="{cap}"/></Arc>"""))
            for a in inside:
                self.at(p, polar(a, 150), "#ff0000")
            for a in outside:
                self.at(p, polar(a, 150), "#000000")

    def test_dash_phase_and_dots(self):
        unit = 2 * math.pi * 150 / 360
        p = self.picture(part(f"""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="0" endAngle="180">
            <Stroke color="#ff0000" thickness="20" dashIntervals="{10 * unit} {10 * unit}" dashPhase="{-5 * unit}"/></Arc>"""))
        for a, color in ((2, "#000000"), (10, "#ff0000"), (20, "#000000"), (30, "#ff0000")):
            self.at(p, polar(a, 150), color)
        p = self.picture(part(f"""<Arc centerX="225" centerY="225" width="300" height="300" startAngle="0" endAngle="180">
            <Stroke color="#ff0000" thickness="20" cap="ROUND" dashIntervals="0 {30 * unit}"/></Arc>"""))
        for a, color in ((0, "#ff0000"), (15, "#000000"), (30, "#ff0000"), (60, "#ff0000")):
            self.at(p, polar(a, 150), color)

    def test_nothing_that_is_drawn_off_the_screen(self):
        for name, xml in {**faces.ALL, "arc": watchface(part('<Arc centerX="1" centerY="1" width="9" height="9" startAngle="0" endAngle="9">'
                                                              '<Stroke color="#ff0000" thickness="1"/></Arc>'))}.items():
            files, _ = facekit.convert(xml)
            for path, data in package.layout("test", files, {}).items():
                self.assertFalse(path.endswith((".qsb", ".frag")), path)
                if path.endswith(".qml"):
                    code = "\n".join(l for l in data.decode().splitlines() if not l.strip().startswith("//"))
                    for word in ("ShaderEffect", "grabToImage", "Canvas"):
                        self.assertNotIn(word, code, (name, path))


class InOldOpenGLES(Shapes):
    """All the shapes again, in OpenGL ES 2"""

    def setUp(self):
        os.environ["WFF_GLES_VERSION"] = "2 0"

    def tearDown(self):
        del os.environ["WFF_GLES_VERSION"]


class TextAndPictures(Rendered):
    def test_box_font_is_where_its_metrics_put_it(self):
        text = '<Text align="{}"><Font family="box" size="100" color="#ff0000">8</Font></Text>'
        for align, x in (("START", 100), ("CENTER", 175), ("END", 250)):
            with self.subTest(align):
                p = self.picture(part(text.format(align), "PartText", x=100, y=100, width=200, height=200))
                # 50 wide with the box from 5 to 45; 100 high from 150, the box from 10 to 80 of that
                for dx, dy, color in ((7, 13, "#ff0000"), (43, 77, "#ff0000"), (2, 45, "#000000"), (48, 45, "#000000"), (25, 6, "#000000"),
                                      (25, 84, "#000000")):
                    self.at(p, (x + dx, 150 + dy), color)

    def test_two_fonts_share_a_baseline(self):
        p = self.picture(part('<Text align="START"><Font family="box" size="100" color="#ff0000">8</Font>'
                              '<Font family="box" size="50" color="#00ff00">8</Font></Text>', "PartText", x=0, y=100, width=200, height=100))
        # Baseline at 180: the small one is 35 high above it and starts at 50
        for where, color in (((25, 177), "#ff0000"), ((62, 177), "#00ff00"), ((62, 148), "#00ff00"), ((62, 141), "#000000"), ((62, 184), "#000000")):
            self.at(p, where, color)

    def test_bitmap_font(self):
        head = ('<BitmapFonts><BitmapFont name="b"><Character name="1" resource="white" width="40" height="40"/>'
                '<Character name="2" resource="grey" width="40" height="40"/><Word name="12" resource="wide" width="80" height="40"/></BitmapFont></BitmapFonts>')
        body = '<Text><BitmapFont family="b" size="20" color="{}">{}</BitmapFont></Text>'
        p = self.picture(part(body.format("#ff0000", "21"), "PartText", x=100, y=100, width=100, height=100)
                         + part(body.format("#ffffff", "12"), "PartText", x=300, y=100, width=100, height=100), head)
        # Two cells of 20 in the middle of 100, tinted
        for where, color in (((135, 150), "#800000"), ((165, 150), "#ff0000"), ((127, 150), "#000000"), ((173, 150), "#000000"),
                             ((150, 138), "#000000"), ((335, 150), "#00ff00"), ((365, 150), "#00ff00")):
            self.at(p, where, color)

    def test_picture_and_tint(self):
        p = self.picture(part('<Image resource="white"/>', "PartImage", x=10, y=10, width=100, height=50)
                         + part('<Image resource="grey"/>', "PartImage", x=200, y=10, width=40, height=40, tintColor="#ff8000"))
        for where, color in (((12, 12), "#ffffff"), ((107, 57), "#ffffff"), ((113, 30), "#000000"), ((220, 30), "#804000")):
            self.at(p, where, color)

    def test_tints_of_a_configuration(self):
        head = ('<UserConfigurations><ColorConfiguration id="c" displayName="c" defaultValue="a"><ColorOption id="a" colors="#ff8000"/>'
                '<ColorOption id="b" colors="#80ff8000"/></ColorConfiguration></UserConfigurations><BitmapFonts><BitmapFont name="b">'
                '<Character name="1" resource="green" width="40" height="40"/></BitmapFont></BitmapFonts>')
        images = {"green": (".png", facekit.picture(40, 40, "#00ff00")), "white": (".png", facekit.picture(40, 40, "#ffffff"))}
        scene = (part('<Image resource="green"/>', "PartImage", x=0, y=0, width=40, height=40, tintColor="[CONFIGURATION.c.0]")
                 + part('<Image resource="white"/>', "PartImage", x=100, y=0, width=40, height=40, tintColor="[CONFIGURATION.c.0]")
                 + part('<HourHand x="200" y="0" width="40" height="40" resource="green" tintColor="[CONFIGURATION.c.0]"/>', "AnalogClock")
                 + part('<Text><BitmapFont family="b" size="40" color="[CONFIGURATION.c.0]">1</BitmapFont></Text>', "PartText", x=300, y=0, width=40, height=40))
        (a, b), said, _ = render(watchface(scene, head), [{}, {"conf": {"/org/asteroidos/watchfaces/test/c": "b"}}], images=images)
        self.assertEqual(said, [])
        for where, first, second in (((20, 20), "#008000", "#004000"), ((120, 20), "#ff8000", "#804000"), ((220, 20), "#008000", "#004000"),
                                     ((320, 20), "#008000", "#004000")):
            self.at(a, where, first)
            self.at(b, where, second)

    def test_filter_below_a_tint(self):
        head = ('<UserConfigurations><ColorConfiguration id="c" displayName="c" defaultValue="a"><ColorOption id="a" colors="#ffffff"/>'
                "</ColorConfiguration></UserConfigurations>")
        body = '<Image resource="white"/><ImageFilters><HsbFilter brightness="0.5"/></ImageFilters>'
        for tint, more in (("#ffffff", ""), ("[CONFIGURATION.c.0]", ""), ("#000000", '<Transform target="tintColor" value="#ffffff"/>')):
            p = self.picture(part(body + more, "PartImage", x=0, y=0, width=40, height=40, tintColor=tint), head)
            self.at(p, (20, 20), "#7f7f7f")

    def test_tint_that_changes(self):
        scene = part('<Image resource="white"/><Variant mode="AMBIENT" target="tintColor" value="#80ff8000"/>', "PartImage", x=0, y=0, width=40, height=40,
                     tintColor="#00ff00")
        (a, b), said, _ = render(watchface(scene), [{}, {"ambient": True}])
        self.assertEqual(said, [])
        self.at(a, (20, 20), "#00ff00")
        self.at(b, (20, 20), "#804000")
        _, entries = facekit.convert(watchface(scene.replace("white", "wide")))
        self.assertTrue(any("as if it were grey" in e.message for e in entries))

    def test_transparent_tint_of_a_group(self):
        p = self.picture('<Group name="g" x="0" y="0" width="450" height="450" tintColor="#80ff8000">'
                         + part('<Rectangle x="0" y="0" width="100" height="100"><Fill color="#ffffff"/></Rectangle>') + "</Group>")
        self.at(p, (50, 50), "#804000")

    def test_tint_of_a_group(self):
        p = self.picture('<Group name="g" x="0" y="0" width="450" height="450" tintColor="#ff0000">'
                         + part('<Rectangle x="0" y="0" width="100" height="100"><Fill color="#ffffff"/></Rectangle>') + "</Group>")
        self.at(p, (50, 50), "#ff0000")

    def test_circular_text(self):
        p = self.picture(part('<TextCircular align="CENTER" centerX="225" centerY="225" width="300" height="300" startAngle="0" endAngle="180">'
                              '<Font family="box" size="40" color="#ff0000">8</Font></TextCircular>', "PartText"))
        # One glyph in the middle of the arc, at three o'clock, the middle of its line on the circle
        self.at(p, (375, 225), "#ff0000")
        self.at(p, (375, 260), "#000000")


class Data(Rendered):
    BAR = '<Rectangle x="0" y="{y}" width="1" height="20"><Fill color="#ff0000"/><Transform target="width" value="{value}"/></Rectangle>'

    def bars(self, *values):
        return part("".join(self.BAR.format(y=30 * i, value=v) for i, v in enumerate(values)))

    def width(self, picture, row):
        line = [picture.getpixel((x, 30 * row + 10)) for x in range(450)]
        return sum(1 for r, g, b in line if r > 128 and g < 128)

    def test_clock(self):
        scene = self.bars("[HOUR_0_23]", "[HOUR_1_12]", "[MINUTE]", "[SECOND]", "[DAY]", "[MONTH]", "[DAY_OF_WEEK]", "[DAY_OF_YEAR]",
                          "[AMPM_STATE] * 10", "[HOUR_0_11_MINUTE] * 8", "[YEAR] - 2000", "[SECONDS_IN_DAY] / 1000")
        for time, wanted in (("2026-11-30T15:45:59", (15, 3, 45, 59, 30, 11, 2, 334, 10, 30, 26, 57)),
                             ("2026-01-04T00:00:00", (0, 12, 0, 0, 4, 1, 1, 4, 0, 0, 26, 0))):
            with self.subTest(time):
                p = self.picture(scene, state={"time": time})
                self.assertEqual([self.width(p, i) for i in range(len(wanted))], [w for w in wanted])

    def test_watch(self):
        scene = self.bars("[BATTERY_PERCENT]", "[STEP_COUNT] / 100", "[HEART_RATE]", "[UNREAD_NOTIFICATION_COUNT] * 10",
                          "[WEATHER.TEMPERATURE_HIGH] * 10", "[WEATHER.CONDITION] * 10", "[WEATHER.DAYS.1.TEMPERATURE_LOW] * 10")
        weather = {f"/org/asteroidos/weather/{k}": v for k, v in {
            "timestamp-day0": 1796029200, "day0/id": 500, "day0/max-temp": 285, "day1/min-temp": 278}.items()}
        steps = {f"/org/asteroidos/wff2asteroid/steps/{k}": v for k, v in {"day": 20787, "counter": 1000, "total": 2000}.items()}
        p = self.picture(scene, state={"battery": 40, "steps": 4000, "heartRate": 70, "notifications": 3, "conf": {**weather, **steps}})
        self.assertEqual([self.width(p, i) for i in range(7)], [40, 50, 70, 30, 120, 120, 50])
        p = self.picture(scene, state={"battery": 40, "conf": steps, "steps": 10})
        # After a restart of the watch the counter starts again; no weather
        self.assertEqual([self.width(p, i) for i in range(7)], [40, 20, 0, 0, 0, 0, 0])

    def test_old_weather_is_none(self):
        scene = self.bars("[WEATHER.IS_AVAILABLE] * 100")
        for age, wanted in ((3600, 100), (23 * 3600, 100), (25 * 3600, 0)):
            p = self.picture(scene, state={"conf": {"/org/asteroidos/weather/timestamp-day0": 1796036400 - age}})
            self.assertEqual(self.width(p, 0), wanted)

    def test_hands(self):
        hands = "".join(f'<{t} x="220" y="{225 - n}" width="10" height="{n}" pivotX="0.5" pivotY="1" resource="{r}"/>'
                        for t, n, r in (("HourHand", 80, "hand"), ("MinuteHand", 120, "white"), ("SecondHand", 160, "wide")))
        p = self.picture(part(hands, "AnalogClock"), state={"time": "2026-11-30T03:30:45"})
        # The hour hand between three and four, the minute hand down, the second hand to the left
        self.at(p, polar(105, 70), "#ff0000")
        self.at(p, polar(180, 100), "#ffffff")
        self.at(p, polar(270, 150), "#00ff00")

    def test_digital_formats(self):
        def lit(p):
            return sum(1 for x in range(0, 450) if p.getpixel((x, 225))[0] > 128)
        for fmt, hours, time, hour12, glyphs in (("hh:mm", "24", "09:05", False, 5), ("h:mm", "24", "09:05", False, 4), ("h:mm", "12", "00:05", False, 5),
                                                 ("hh:mm:ss", "SYNC_TO_DEVICE", "13:05", True, 8), ("h:mm", "SYNC_TO_DEVICE", "13:05", True, 4),
                                                 ("ss", "24", "13:05", False, 2), ("hh_10", "24", "13:05", False, 1)):
            with self.subTest((fmt, hours, hour12)):
                p = self.picture(part(f'<TimeText x="0" y="0" width="450" height="450" format="{fmt}" hourFormat="{hours}">'
                                      '<Font family="box" size="50" color="#ffffff"/></TimeText>', "DigitalClock"),
                                 state={"time": f"2026-11-30T{time}:00", "hour12": hour12})
                self.assertEqual(round(lit(p) / 20), glyphs)

    def test_ambient(self):
        scene = part('<Rectangle x="0" y="0" width="50" height="50"><Fill color="#ff0000"/></Rectangle><Variant mode="AMBIENT" target="alpha" value="0"/>') \
            + part('<Rectangle x="100" y="0" width="50" height="50"><Fill color="#00ff00"/></Rectangle><Variant mode="AMBIENT" target="alpha" value="255"/>', alpha=0)
        (bright, dark), said, log = render(watchface(scene), [{}, {"ambient": True}])
        self.assertEqual(said, [])
        self.at(bright, (25, 25), "#ff0000")
        self.at(bright, (125, 25), "#000000")
        self.at(dark, (25, 25), "#000000")
        self.at(dark, (125, 25), "#00ff00")

    def test_steps_in_ambient_only_where_they_are_shown(self):
        for alpha, wanted in (("0", "false"), ("255", "true")):
            files, _ = facekit.convert(watchface(part(
                f'<Text><Font family="box" size="20"><Template>%d<Parameter expression="[STEP_COUNT]"/></Template></Font></Text>'
                f'<Variant mode="AMBIENT" target="alpha" value="{alpha}"/>', "PartText")))
            self.assertIn(f"stepsInAmbient: {wanted}", files["test.qml"].decode())

    def test_burn_in_area(self):
        _, _, log = render(watchface(part('<Rectangle x="0" y="0" width="50" height="50"><Fill color="#ff0000"/></Rectangle>', x=100, y=200, width=250,
                                          height=50)), [{}, {"size": 225}])
        self.assertIn("qml: area 100 200 250 50", log)
        self.assertIn("qml: area 50 100 125 25", log)

    def test_configurations(self):
        key = "/org/asteroidos/watchfaces/test/"
        states = [{"conf": {key + "scene/background": "own"}}, {"conf": {key + "scene/background": "own", key + "l": "a", key + "b": "FALSE", key + "c": "g"}}]
        (first, second), said, _ = render(faces.CONFIGURATIONS, states)
        self.assertEqual(said, [])
        # The default flavour chooses b; the background is the second colour
        for where, color in (((25, 25), "#800000"), ((75, 25), "#ff0000"), ((125, 25), "#0000ff"), ((175, 25), "#00ffff"), ((225, 25), "#800000")):
            self.at(first, where, color)
        for where, color in (((25, 25), "#ffffff"), ((75, 25), "#008000"), ((125, 25), "#008000"), ((175, 25), "#008000"), ((225, 25), "#00ffff")):
            self.at(second, where, color)

    def test_condition_that_changes_with_the_seconds(self):
        scene = ('<Condition><Expressions><Expression name="odd">[SECOND] % 2 == 1</Expression></Expressions><Compare expression="odd">'
                 + part('<Rectangle x="0" y="0" width="50" height="50"><Fill color="#ff0000"/></Rectangle>') + "</Compare><Default>"
                 + part('<Rectangle x="0" y="0" width="50" height="50"><Fill color="#00ff00"/></Rectangle>') + "</Default></Condition>")
        (a, b), said, _ = render(watchface(scene), [{"time": "2026-11-30T12:00:01"}, {"time": "2026-11-30T12:00:02"}])
        self.at(a, (25, 25), "#ff0000")
        self.at(b, (25, 25), "#00ff00")

    def test_complication(self):
        bar = part('<Rectangle x="0" y="0" width="1" height="50"><Fill color="#ff0000"/><Transform target="width" '
                   'value="200 * [COMPLICATION.RANGED_VALUE_VALUE] / [COMPLICATION.RANGED_VALUE_MAX]"/></Rectangle>', width=200, height=50)
        dot = part('<Rectangle x="0" y="60" width="50" height="50"><Fill color="#00ff00"/></Rectangle>', width=200, height=200)
        slot = ('<ComplicationSlot slotId="7" x="100" y="100" width="200" height="200" supportedTypes="RANGED_VALUE SHORT_TEXT">'
                '<DefaultProviderPolicy defaultSystemProvider="WATCH_BATTERY" defaultSystemProviderType="RANGED_VALUE"/>'
                f'<BoundingBox x="0" y="0" width="200" height="200"/><Complication type="RANGED_VALUE">{bar}</Complication>'
                f'<Complication type="SHORT_TEXT">{dot}</Complication></ComplicationSlot>')
        key = "/org/asteroidos/watchfaces/test/slot/7"
        (battery, heart, empty), said, _ = render(watchface(slot), [{"battery": 50}, {"conf": {key: "heart-rate"}}, {"conf": {key: ""}}])
        self.assertEqual(said, [])
        self.at(battery, (195, 125), "#ff0000")
        self.at(battery, (205, 125), "#000000")
        self.at(heart, (125, 185), "#00ff00")
        self.at(heart, (125, 125), "#000000")
        self.assertEqual(empty.getcolors(), [(450 * 450, (0, 0, 0))])

    def test_other_sizes(self):
        scene = part('<Rectangle x="0" y="0" width="225" height="225"><Fill color="#ff0000"/></Rectangle>')
        (small,), _, _ = render(watchface(scene), [{"size": 300}])
        self.at(small, (145, 145), "#ff0000")
        self.at(small, (155, 155), "#000000")


class Everything(unittest.TestCase):
    def test_qt_has_nothing_to_say_about_the_faces(self):
        for name, xml in faces.ALL.items():
            with self.subTest(name):
                _, said, _ = render(xml, [{}, {"ambient": True}, {"settings": True} if "configurations" in name else {}])
                self.assertEqual(said, [])


class TintOfAmbientModeOnly(Rendered):
    VARIANT = '<Variant mode="AMBIENT" target="tintColor" value="#ff8000"/>'

    def both(self, scene, head=""):
        pictures, said, _ = render(watchface(scene, head), [{}, {"ambient": True}])
        self.assertEqual(said, [])
        return pictures

    def test_picture(self):
        for name, plain in (("grey", "#808080"), ("wide", "#00ff00")):
            bright, dark = self.both(part(f'<Image resource="{name}"/>{self.VARIANT}', "PartImage", x=100, y=100, width=80, height=40))
            self.at(bright, (140, 120), plain)
            if name == "grey":
                self.at(dark, (140, 120), "#804000")
            self.assertNotEqual(dark.getpixel((140, 120)), bright.getpixel((140, 120)))

    def test_group(self):
        inner = part('<Rectangle x="50" y="50" width="100" height="100"><Fill color="#ffffff"/></Rectangle>')
        bright, dark = self.both(f'<Group name="g" x="0" y="0" width="450" height="450">{self.VARIANT}{inner}</Group>')
        self.at(bright, (100, 100), "#ffffff")
        self.at(dark, (100, 100), "#ff8000")

    def test_icon(self):
        slot = ('<ComplicationSlot slotId="0" displayName="s" x="100" y="100" width="100" height="100" supportedTypes="MONOCHROMATIC_IMAGE">'
                '<DefaultProviderPolicy defaultSystemProvider="WATCH_BATTERY" defaultSystemProviderType="MONOCHROMATIC_IMAGE"/>'
                '<BoundingBox x="0" y="0" width="100" height="100"/><Complication type="MONOCHROMATIC_IMAGE">'
                f'<PartImage x="0" y="0" width="100" height="100"><Image resource="[COMPLICATION.MONOCHROMATIC_IMAGE]"/>{self.VARIANT}</PartImage>'
                "</Complication></ComplicationSlot>")
        bright, dark = self.both(slot)
        self.assertIn((255, 255, 255), {c for _, c in bright.getcolors(100000)})
        self.assertIn((255, 128, 0), {c for _, c in dark.getcolors(100000)})
        self.assertNotIn((255, 255, 255), {c for _, c in dark.getcolors(100000)})

    def test_hand(self):
        hand = ('<AnalogClock x="0" y="0" width="450" height="450"><HourHand resource="hand" x="215" y="100" width="10" height="125" pivotX="0.5" '
                f'pivotY="1">{self.VARIANT}</HourHand></AnalogClock>')
        bright, dark = self.both(hand)
        self.at(bright, (220, 150), "#ff0000")
        self.assertNotEqual(dark.getpixel((220, 150)), bright.getpixel((220, 150)))

    def test_added(self):
        scene = part('<Image resource="white"/><Transform target="tintColor" value="#00ff00" mode="BY"/>', "PartImage", x=100, y=100, width=40, height=40)
        self.at(self.both(scene)[0], (120, 120), "#00ff00")

    def test_written_as_nothing(self):
        bright, dark = self.both(part(f'<Image resource="white"/>{self.VARIANT}', "PartImage", x=100, y=100, width=40, height=40, tintColor=""))
        self.at(bright, (120, 120), "#ffffff")
        self.at(dark, (120, 120), "#ff8000")


if __name__ == "__main__":
    unittest.main()
