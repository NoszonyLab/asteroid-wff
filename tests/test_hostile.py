# SPDX-License-Identifier: GPL-3.0-or-later
"""Input that nobody should make, and somebody will."""
import math
import pathlib
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest

import facekit
from facekit import convert, part, watchface
from test_render import render
from wff2asteroid import apk, package
from wff2asteroid.report import ConversionError

NASTY = ['"; Qt.quit(); "', "${1}", "`", "\\", "\\\" }", "\n}\nQtObject{", "</x>", "'", " ", "a-b", "a_b", "²", "1", "../../x", "", "root", "id"]


def esc(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;").replace("\n", "&#10;"))


def text_part(body, **kw):
    return part(f'<Text><Font family="box" size="20">{body}</Font></Text>', "PartText", **kw)


def bar(value, **kw):
    return part(f'<Rectangle x="0" y="0" width="1" height="20"><Fill color="#ff0000"/><Transform target="width" value="{value}"/></Rectangle>', **kw)


def refused(xml, **kw):
    return [e.message for e in convert(xml, **kw)[1] if e.kind == "refused"]


class Names(unittest.TestCase):
    def test_texts_and_names_stay_what_they_are(self):
        options = "".join(f'<ListOption id="{esc(n)}" displayName="{esc(n)}"/>' for n in NASTY)
        configurations = "".join(f'<ListConfiguration id="{esc(n)}" displayName="{esc(n)}" defaultValue="a-b">{options}</ListConfiguration>'
                                 for n in NASTY)
        slots = "".join(f'<ComplicationSlot slotId="{esc(n)}" displayName="{esc(n)}" x="0" y="0" width="9" height="9" supportedTypes="SHORT_TEXT">'
                        f'<BoundingBox x="0" y="0" width="9" height="9"/><Complication type="SHORT_TEXT"/></ComplicationSlot>' for n in NASTY)
        texts = "".join(text_part(esc(n) + f"<Template>{esc(n)}</Template>") for n in NASTY)
        bitmaps = "".join(f'<BitmapFont name="{esc(n)}"><Character name="{esc(n)}" resource="white" width="9" height="9"/></BitmapFont>' for n in NASTY)
        used = "".join(part(f'<Text><BitmapFont family="{esc(n)}" size="9">x</BitmapFont></Text>', "PartText") for n in NASTY)
        chosen = "".join(f'<ListConfiguration id="{esc(n)}"><ListOption id="{esc(n)}">{text_part("x")}</ListOption></ListConfiguration>' for n in NASTY)
        xml = watchface(texts + used + chosen + slots, f"<UserConfigurations>{configurations}</UserConfigurations><BitmapFonts>{bitmaps}</BitmapFonts>")
        pictures, said, _ = render(xml, [{}, {"settings": True}])
        self.assertEqual(said, [])

    def test_the_same_id_twice(self):
        configuration = '<ListConfiguration id="a" displayName="a" defaultValue="o"><ListOption id="o"/></ListConfiguration>'
        slot = ('<ComplicationSlot slotId="0" x="0" y="0" width="9" height="9" supportedTypes="SHORT_TEXT"><BoundingBox x="0" y="0" width="9" height="9"/>'
                '<Complication type="SHORT_TEXT"/></ComplicationSlot>')
        reference = '<Reference name="r" source="alpha" defaultValue="1"/>'
        for xml in (watchface("", f"<UserConfigurations>{configuration * 2}</UserConfigurations>"), watchface(slot * 2),
                    watchface(part(reference * 2 + '<Rectangle x="0" y="0" width="9" height="9"/>'))):
            with self.subTest(xml), self.assertRaises(ConversionError):
                convert(xml)

    def test_pictures_of_like_names(self):
        images = {"a-b": (".png", facekit.picture(9, 9, "red")), "a_b": (".png", facekit.picture(9, 9, "blue"))}
        (p,), said, _ = render(watchface(part('<Image resource="a-b"/>', "PartImage", width=50) + part('<Image resource="a_b"/>', "PartImage", x=100, width=50)),
                               [{}], images=images)
        self.assertEqual([p.getpixel((25, 25)), p.getpixel((125, 25))], [(255, 0, 0), (0, 0, 255)])

    def test_paths(self):
        files, _ = convert(watchface(part('<Image resource="../../../evil"/>', "PartImage")), images={"evil": (".png", facekit.picture(9, 9, "red"))})
        for path in package.layout("test", files, {}):
            self.assertNotIn("..", path)

    def test_label_in_the_package(self):
        data = package.ipk("test", {}, "1\nX: y", "A\nConflicts: asteroid-launcher\r\nEssential: yes Z: z", "MIT\nQ: q")
        self.assertEqual(data.count(b"Conflicts"), 0)       # it is compressed
        with tempfile.TemporaryDirectory() as t:
            pathlib.Path(t, "x").write_bytes(data)
            subprocess.run(["ar", "x", "x"], cwd=t, check=True)
            control = tarfile.open(f"{t}/control.tar.gz").extractfile("./control").read().decode()
        self.assertEqual([line.split(":")[0] for line in control.splitlines()],
                         ["Package", "Version", "Description", "Section", "Priority", "Maintainer", "License", "Architecture", "OE", "Installed-Size"])

    def test_labels_without_latin_letters(self):
        self.assertNotEqual(package.slug("時計", "a.b.one"), package.slug("時計", "a.b.two"))


class Values(unittest.TestCase):
    def test_wrong_values_are_errors_and_not_tracebacks(self):
        color = '<UserConfigurations><ColorConfiguration id="c" displayName="c" defaultValue="o"><ColorOption id="o" colors="#ff0000"/></ColorConfiguration></UserConfigurations>'
        for xml in (watchface(bar("1e999")), watchface(bar("(" * 3000 + "1" + ")" * 3000)), watchface(bar("-" * 3000 + "1")),
                    watchface(bar("+".join("1" * 3000))), watchface(bar("1", x="NaN")), watchface(bar("1", x="INF")), watchface(bar("1", x="1_0")),
                    watchface(part('<Arc centerX="1" centerY="1" width="9" height="9" startAngle="0" endAngle="9"><WeightedStroke colors="#ff0000" '
                                   'weights="0 0" thickness="1"/></Arc>')),
                    watchface(part('<Text><Font family="box" size="20" letterSpacing="x">a</Font></Text>', "PartText")),
                    '<Group name="g" x="0" y="0" width="9" height="9">' * 2000):
            with self.subTest(xml[:200]), self.assertRaises(ConversionError):
                convert(xml)
        for xml in (watchface(bar("[CONFIGURATION.c.abc]"), color), watchface(bar("[CONFIGURATION.c.7]"), color),
                    watchface(part('<Text align="[X]"><Font family="box" size="20" weight="[X]">a</Font></Text>', "PartText")),
                    watchface(part('<Arc centerX="1" centerY="1" width="9" height="9" startAngle="0" endAngle="9"><Stroke color="#ff0000" thickness="1" '
                                   'cap="[X]"/></Arc>')), watchface(text_part('<Template>%99999999d<Parameter expression="1"/></Template>'))):
            with self.subTest(xml[:200]):
                self.assertTrue(refused(xml))
        convert(watchface("", '<Metadata key="STEP_GOAL" value="²"/>'))

    def test_references(self):
        chain = part('<Reference name="r0" source="alpha" defaultValue="1"/><Transform target="alpha" value="100"/><Rectangle x="0" y="0" width="9" height="9"><Fill color="#ff0000"/></Rectangle>')
        for i in range(1, 40):
            chain += part(f'<Reference name="r{i}" source="alpha" defaultValue="1"/><Transform target="alpha" value="([REFERENCE.r{i - 1}] + '
                          f'[REFERENCE.r{i - 1}]) / 2"/><Rectangle x="0" y="0" width="9" height="9"><Fill color="#ff0000"/></Rectangle>')
        files, _ = convert(watchface(chain))
        self.assertLess(len(files["test.qml"]), 60000)
        (p,), said, _ = render(watchface(chain + part('<Rectangle x="0" y="50" width="1" height="20"><Fill color="#ff0000"/><Transform target="width" '
                                                      'value="[REFERENCE.r39]"/></Rectangle>')), [{}])
        self.assertEqual(said, [])
        self.assertEqual(sum(1 for x in range(450) if p.getpixel((x, 60))[0] > 128), 100)
        with self.assertRaises(ConversionError):
            convert(watchface(part('<Reference name="r" source="alpha" defaultValue="1"/><Transform target="alpha" value="[REFERENCE.r]"/>'
                                   '<Rectangle x="0" y="0" width="9" height="9"><Fill color="#ff0000"/></Rectangle>')))

    def test_more_than_a_face_can_need(self):
        text = part('<TextCircular centerX="9" centerY="9" width="9" height="9" startAngle="0" endAngle="9"><Font family="box" size="9">' + "x" * 200000
                    + "</Font></TextCircular>", "PartText")
        chain = part('<Reference name="r0" source="alpha"/>')
        for i in range(1, 60):
            chain = part(f'<Reference name="r{i}" source="alpha" defaultValue="1"/><Transform target="alpha" value="[REFERENCE.r{i - 1}]"/>') + chain
        for xml in (watchface(bar("1", width="1e99")), watchface(bar("1", width="100000")), watchface(text), watchface(chain),
                    watchface(bar("numberFormat('#," + "0" * 100000 + "', [SECOND])")),
                    watchface(part('<Line startX="0" startY="0" endX="9" endY="9"><Stroke color="#ff0000" thickness="1" dashIntervals="0.001 0.001"/></Line>'))):
            with self.subTest(xml[:200]), self.assertRaises(ConversionError):
                convert(xml)

    def test_sizes_by_expressions_are_bounded(self):
        for size in ("1e30", "[SECOND] * 1000000", "[SECOND] / 0"):
            xml = watchface(f'<Group name="g" x="0" y="0" width="10" height="10" tintColor="#ff0000"><Transform target="width" value="{size}"/>'
                            f'<Transform target="height" value="{size}"/>'
                            + part('<Rectangle x="0" y="0" width="9" height="9"><Stroke color="#ffffff" thickness="1" dashIntervals="1 1"/>'
                                   f'<Transform target="width" value="{size}"/><Transform target="height" value="{size}"/></Rectangle>') + "</Group>")
            with self.subTest(size):
                if size == "1e30":
                    with self.assertRaises(ConversionError):
                        convert(xml)
                else:
                    self.assertEqual(render(xml, [{"time": "2026-11-30T12:00:05"}])[1], [])

    def test_long_string_resource(self):
        with self.assertRaises(ConversionError):
            convert(watchface(text_part("@string/long")), strings={"long": {"": "x", "pl": "x" * 100000}})

    def test_as_round_as_can_be(self):
        convert(watchface(part('<RoundRectangle x="0" y="0" width="9" height="9" cornerRadiusX="9999" cornerRadiusY="9999"><Fill color="#ff0000"/></RoundRectangle>')))

    def test_values_are_taken_as_they_are_written(self):
        for a, b in (('align="end"', "END"), ('weight="bold"', "BOLD")):
            at = a if "align" in a else ""
            font = a if "weight" in a else ""
            self.assertTrue(refused(watchface(part(f'<Text {at}><Font family="box" size="20" {font}>a</Font></Text>', "PartText"))))
        self.assertFalse(refused(watchface(part('<Text ellipsis="true"><Font family="box" size="20">a</Font></Text>', "PartText"))))

    def test_options_with_different_numbers_of_colours(self):
        head = ('<UserConfigurations><ColorConfiguration id="c" displayName="c" defaultValue="a"><ColorOption id="a" colors="#ff0000 #00ff00 #0000ff"/>'
                '<ColorOption id="b" colors="#ff0000"/></ColorConfiguration></UserConfigurations>')
        self.assertTrue(refused(watchface(part('<Rectangle x="0" y="0" width="9" height="9"><Fill color="#ffffff"><LinearGradient startX="0" startY="0" endX="9" '
                                               'endY="0" colors="[CONFIGURATION.c]" positions="0 0.5 1"/></Fill></Rectangle>'), head)))

    def test_names_that_look_like_a_tint(self):
        images = {"white": (".png", facekit.picture(9, 9, "white")), "white#ff0000": (".png", facekit.picture(9, 9, "blue"))}
        fonts = "".join(f'<BitmapFont name="{n}"><Character name="x" resource="white" width="9" height="9"/></BitmapFont>' for n in ("d", "d#ff0000"))
        text = '<Text><BitmapFont family="{}" size="9" color="{}">x</BitmapFont></Text>'
        xml = watchface(part('<Image resource="white"/>', "PartImage", width=50, tintColor="#ff0000") + part('<Image resource="white#ff0000"/>', "PartImage", x=100, width=50)
                        + part(text.format("d", "#ff0000"), "PartText") + part(text.format("d#ff0000", "#ffffff"), "PartText"), f"<BitmapFonts>{fonts}</BitmapFonts>")
        (p,), said, _ = render(xml, [{}], images=images)
        self.assertEqual((said, p.getpixel((25, 25)), p.getpixel((125, 25))), ([], (255, 0, 0), (0, 0, 255)))

    def test_stale_configuration(self):
        xml = watchface(part('<Rectangle x="0" y="0" width="50" height="50"><Fill color="[CONFIGURATION.c.0]"/></Rectangle>'),
                        '<UserConfigurations><ColorConfiguration id="c" displayName="c" defaultValue="o"><ColorOption id="o" colors="#ff0000"/>'
                        '</ColorConfiguration></UserConfigurations>')
        (p,), said, _ = render(xml, [{"conf": {"/org/asteroidos/watchfaces/test/c": "gone"}}])
        self.assertEqual((said, p.getpixel((25, 25))), ([], (255, 0, 0)))

    def test_hand_with_a_variant(self):
        hand = '<HourHand x="200" y="100" width="10" height="100" resource="hand"><Variant mode="AMBIENT" target="{}" value="{}"/></HourHand>'
        self.assertTrue(refused(watchface(part(hand.format("scaleX", 2), "AnalogClock"))))
        _, said, _ = render(watchface(part(hand.format("alpha", 128), "AnalogClock")), [{"ambient": True}])
        self.assertEqual(said, [])


class SaidAloud(unittest.TestCase):
    def said(self, xml, word):
        entries = [str(e) for e in convert(xml)[1]]
        self.assertTrue(any(word in e for e in entries), (word, entries))

    def test_what_was_dropped_without_a_word(self):
        arc = '<Arc centerX="99" centerY="99" width="100" height="{}" startAngle="0" endAngle="90" {}><WeightedStroke colors="#ff0000" weights="1" thickness="3"/></Arc>'
        self.said(watchface(part(arc.format(50, ""))), "WeightedStroke")
        self.said(watchface(part(arc.format(100, 'direction="COUNTER_CLOCKWISE"'))), "WeightedStroke")
        self.said(watchface(part('<Rectangle x="0" y="0" width="9" height="9"><Fill color="#ff0000"><SweepGradient centerX="1" centerY="1" startAngle="0" '
                                 'endAngle="9" colors="#ff0000 #00ff00" positions="0 1"><Transform target="endAngle" value="[SECOND]"/></SweepGradient>'
                                 "</Fill></Rectangle>")), "SweepGradient")
        self.said(watchface(part('<Text maxLines="3" isAutoSize="TRUE"><BitmapFont family="b" size="9">x</BitmapFont></Text>', "PartText"),
                            '<BitmapFonts><BitmapFont name="b"><Character name="x" resource="white" width="9" height="9"/></BitmapFont></BitmapFonts>'),
                  "neither shortened")
        self.said(watchface(part('<Transform target="scaleX" value="[SECOND]"><Animation duration="1"/></Transform><Rectangle x="0" y="0" width="9" height="9"/>')),
                  "no animation of scaleX")
        self.said(watchface("", '<Metadata key="PREVIEW_TIME" value="10:10:10"/>'), "PREVIEW_TIME")
        self.said(watchface(part('<Text><Font family="box" size="20" width="CONDENSED">a</Font></Text>', "PartText")), "width of a font")
        self.said(watchface(part('<Arc centerX="1" centerY="1" width="9" height="9" startAngle="0" endAngle="9"><Fill color="#ff0000"/></Arc>')), "Fill of Arc")

    def test_stroke_beside_a_weighted_one_is_drawn(self):
        files, _ = convert(watchface(part('<Arc centerX="99" centerY="99" width="100" height="100" startAngle="0" endAngle="90"><Stroke color="#0000ff" '
                                          'thickness="3"/><WeightedStroke colors="#ff0000" weights="1" thickness="3"/></Arc>')))
        self.assertIn('color: "#0000ff"', files["test.qml"].decode())

    def test_type_of_the_default_provider(self):
        slot = ('<ComplicationSlot slotId="0" x="0" y="0" width="100" height="100" supportedTypes="RANGED_VALUE SHORT_TEXT"><DefaultProviderPolicy '
                'defaultSystemProvider="WATCH_BATTERY" defaultSystemProviderType="SHORT_TEXT"/><BoundingBox x="0" y="0" width="9" height="9"/>'
                '<Complication type="RANGED_VALUE">{}</Complication><Complication type="SHORT_TEXT">{}</Complication></ComplicationSlot>')
        square = '<Rectangle x="0" y="0" width="50" height="50"><Fill color="{}"/></Rectangle>'
        (p,), said, _ = render(watchface(slot.format(part(square.format("#ff0000")), part(square.format("#00ff00")))), [{}])
        self.assertEqual((said, p.getpixel((25, 25))), ([], (0, 255, 0)))


class Meaning(unittest.TestCase):
    def test_counter_clockwise_is_the_same_for_circles_and_ellipses(self):
        for start, end, angle in ((90, 0, 45), (0, 90, 225)):
            for height in (300, 299):
                (p,), _, _ = render(watchface(part(f'<Arc centerX="225" centerY="225" width="300" height="{height}" startAngle="{start}" endAngle="{end}" '
                                                   'direction="COUNTER_CLOCKWISE"><Stroke color="#ff0000" thickness="20"/></Arc>')), [{}])
                for a in (45, 225):
                    with self.subTest((start, end, height, a)):

                        x, y = 225 + 150 * math.sin(math.radians(a)), 225 - 150 * math.cos(math.radians(a))
                        seen = p.getpixel((int(x), int(y)))[0] > 128
                        self.assertEqual(seen, a == 45 if start == 90 else True if a == 225 else False)

    def test_icu_text_follows_the_clock(self):
        text = text_part("<Template>%s<Parameter expression=\"icuText('{}')\"/></Template>")
        fast, _ = convert(watchface(text.replace("{}", "HH:mm:ss")))
        slow, _ = convert(watchface(text.replace("{}", "HH:mm")))
        self.assertIn("root.now.getTime()", fast["test.qml"].decode())
        self.assertIn("root.minuteNow.getTime()", slow["test.qml"].decode())
        self.assertNotIn("text: String(Wff.icuText(\"HH:mm\", root.now", slow["test.qml"].decode())

    def ambient(self, xml):
        line = next(l for l in convert(xml)[0]["test.qml"].decode().splitlines() if "stepsInAmbient" in l)
        return line.split(":", 1)[1].strip()

    def test_steps_in_ambient(self):
        steps = text_part('<Template>%d<Parameter expression="[ STEP_COUNT ]"/></Template>')
        hidden = text_part('<Template>%d<Parameter expression="[STEP_COUNT]"/></Template>', alpha=0)
        goal = text_part('<Template>%d<Parameter expression="[STEP_GOAL]"/></Template>')
        self.assertEqual(self.ambient(watchface(steps)), "true")
        self.assertEqual(self.ambient(watchface(hidden + goal)), "false")
        self.assertEqual(self.ambient(watchface(
            part('<Reference name="r" source="alpha" defaultValue="1"/><Transform target="alpha" value="[STEP_COUNT]"/><Variant mode="AMBIENT" target="alpha" '
                 'value="0"/><Rectangle x="0" y="0" width="9" height="9"><Fill color="#ff0000"/></Rectangle>') + bar("[REFERENCE.r]"))), "true")
        head = '<UserConfigurations><ListConfiguration id="l" displayName="l" defaultValue="a"><ListOption id="a"/><ListOption id="b"/></ListConfiguration></UserConfigurations>'
        self.assertEqual(self.ambient(watchface(f'<ListConfiguration id="l"><ListOption id="a">{goal}</ListOption><ListOption id="b">{steps}</ListOption>'
                                                "</ListConfiguration>", head)), 'root.option_l === "b"')

    def test_steps_of_days_before_are_not_of_today(self):
        conf = {f"/org/asteroidos/wff2asteroid/steps/{k}": v for k, v in {"day": 20784, "counter": 1000, "total": 2000}.items()}
        (p,), _, _ = render(watchface(bar("[STEP_COUNT] / 100")), [{"steps": 30000, "conf": conf}])
        self.assertEqual(sum(1 for x in range(450) if p.getpixel((x, 10))[0] > 128), 0)


class Apks(unittest.TestCase):
    def pool(self, count, length):
        text = struct.pack("<H", 0x8000 | length >> 16) + struct.pack("<H", length & 0xFFFF) + b"a\0" * length
        offsets = b"\0\0\0\0" * count
        head = 28
        size = head + len(offsets) + len(text)
        return struct.pack("<HHIIIIII", apk.STRING_POOL, head, size, count, 0, 0, head + len(offsets), 0) + offsets + text

    def test_string_pool_that_grows(self):
        pool = apk.StringPool(self.pool(1000, 1 << 20), 0)
        with self.assertRaises(ConversionError):
            for i in range(1000):
                pool[i]

    def test_claims_of_more_than_there_is(self):
        chunk = struct.pack("<HHIBBHII", apk.TYPE, 84, 84, 1, 0, 0, 200000, 84) + b"\x40\0\0\0" + b"\0" * 60
        pool = struct.pack("<HHIIIIII", apk.STRING_POOL, 28, 28, 0, 0, 0, 28, 0)
        package = struct.pack("<HHII", apk.PACKAGE, 288, 288 + 56 + 84, 0x7F) + b"\0" * 256 + struct.pack("<IIIII", 288, 0, 316, 0, 0) + pool * 2 + chunk
        table = struct.pack("<HHII", apk.TABLE, 12, 12 + len(package), 1) + package
        with self.assertRaises(ConversionError):
            apk.Table(table)
        start = struct.pack("<HHIIIIIHHHHHH", apk.XML_START, 16, 36, 0, 0, 0, 0, 20, 0, 65535, 0, 0, 0)
        with self.assertRaises(ConversionError):
            apk.binary_xml(struct.pack("<HHI", apk.XML, 8, 8 + len(start)) + start)

    def test_not_quite_zip(self):
        with tempfile.TemporaryDirectory() as t:
            whole = (pathlib.Path(__file__).parent / "project.apk").read_bytes()
            for i, data in enumerate((whole[:-30], whole[:200] + b"\xff" * 400 + whole[600:], b"PK\x03\x04")):
                file = pathlib.Path(t, f"{i}.apk")
                file.write_bytes(data)
                done = subprocess.run([sys.executable, "-m", "wff2asteroid", str(file), "-o", f"{t}/out"], capture_output=True, text=True)
                with self.subTest(i):
                    self.assertEqual(done.returncode, 1)
                    self.assertNotIn("Traceback", done.stderr)

    def test_damaged_font(self):
        with self.assertRaises(ConversionError):
            convert(watchface(text_part("a")), fonts={"box": b"\0\1\0\0" + b"\xff" * 100})


if __name__ == "__main__":
    unittest.main()
