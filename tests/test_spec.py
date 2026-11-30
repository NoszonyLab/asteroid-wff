# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
import xml.etree.ElementTree as ET

import faces
from facekit import convert, part, watchface
from wff2asteroid import coverage, emit, expr, sources

NAMES = coverage.NAMES


class Tables(unittest.TestCase):
    def test_every_element_has_an_entry(self):
        self.assertEqual(set(coverage.ELEMENTS), set(NAMES["elements"]))

    def test_every_source_has_an_entry(self):
        self.assertEqual(sources.known(), set(NAMES["sources"]))

    def test_every_function_has_an_entry(self):
        self.assertEqual(set(expr.FUNCTIONS), set(NAMES["functions"]))

    def test_every_value_of_an_attribute_that_is_looked_up(self):
        e = NAMES["elements"]
        self.assertEqual(set(emit.ALIGN), set(e["Text"]["align"]))
        self.assertEqual(set(emit.VERTICAL), set(e["Text"]["verticalAlign"]))
        self.assertEqual(set(emit.WEIGHTS), set(e["Font"]["weight"]))
        self.assertEqual(set(emit.WIDTHS), set(e["Font"]["width"]))
        self.assertEqual(set(emit.EASING) | {"CUBIC_BEZIER"}, set(e["Animation"]["interpolation"]))


class Faces(unittest.TestCase):
    def test_the_faces_have_every_element_and_attribute_that_is_not_refused(self):
        found = {}
        for xml in faces.ALL.values():
            for node in ET.fromstring(xml).iter():
                found.setdefault(node.tag, set()).update(node.attrib)
        for element, attributes in NAMES["elements"].items():
            if coverage.kind(element) != coverage.REFUSED:
                refused = {a for e, a in coverage.REFUSED_ATTRIBUTES if e == element}
                self.assertEqual(set(attributes) - refused - found.get(element, set()), set(), element)

    def test_nothing_of_them_is_refused_or_passed_by(self):
        for name, xml in faces.ALL.items():
            with self.subTest(name):
                self.assertEqual([str(e) for e in convert(xml)[1] if e.kind == "refused"], [])

    def test_every_refused_element_is_reported(self):
        draw = part('<Rectangle x="0" y="0" width="9" height="9"><Fill color="#ffffff"/></Rectangle>')
        inside = {
            "Launch": watchface(part('<Launch target="ALARM"/><Rectangle x="0" y="0" width="9" height="9"><Fill color="#ffffff"/></Rectangle>')),
            "Localization": watchface(part('<Localization timeZone="Asia/Seoul" locales="ko_KR" calendar="GREGORIAN"/><Rectangle x="0" y="0" '
                                           'width="9" height="9"><Fill color="#ffffff"/></Rectangle>')),
            "Images": watchface(part('<Images change="TAP" changeDirection="FORWARD"><Image resource="white"/></Images>', "PartImage")),
            "Photos": watchface(part('<Photos source="[CONFIGURATION.p]" defaultImageResource="white" change="TAP" changeAfterEvery="1"/>', "PartImage")),
            "PartAnimatedImage": watchface(part('<AnimationController play="TAP"/><AnimatedImage resource="white" format="AGIF"/>', "PartAnimatedImage")),
            "PhotosConfiguration": watchface(draw, '<UserConfigurations><PhotosConfiguration id="p" configType="SINGLE"/></UserConfigurations>'),
        }
        for element, xml in inside.items():
            with self.subTest(element):
                self.assertTrue(any(element in e.message for e in convert(xml)[1] if e.kind == "refused"))
        # The rest of them can only be inside one of these
        rest = {e for e in coverage.ELEMENTS if coverage.kind(e) == coverage.REFUSED} - set(inside)
        self.assertEqual(rest, {"AnimatedImage", "AnimatedImages", "SequenceImages", "AnimationController", "Thumbnail"})

    def test_every_refused_attribute_is_reported(self):
        xml = watchface(part('<Text><Font family="box" size="20"><InlineImage resource="white" source="[DAY]" width="9" height="9"/></Font></Text>', "PartText"))
        self.assertTrue(any("InlineImage" in e.message for e in convert(xml)[1] if e.kind == "refused"))
        self.assertEqual(coverage.REFUSED_ATTRIBUTES, {("InlineImage", "source")})

    def test_unknown_names_are_refused(self):
        rectangle = '<Rectangle x="0" y="0" width="9" height="9"><Fill color="#ffffff"/></Rectangle>'
        for xml in (watchface(part(rectangle, sparkle="1")), watchface(part(rectangle) + "<Glitter/>"),
                    watchface(part(rectangle, renderMode="SIDEWAYS")),
                    watchface(part(rectangle + '<Variant mode="AMBIENT" target="sparkle" value="0"/>')),
                    watchface(part(rectangle + "<Template>x</Template>"))):
            with self.subTest(xml):
                self.assertTrue([e for e in convert(xml)[1] if e.kind == "refused"])

    def test_every_refused_source_is_reported(self):
        for name in sources.REFUSED:
            xml = watchface(part(f'<Text><Font family="box" size="20"><Template>%s<Parameter expression="[{name.replace(".n.", ".1.")}]"/>'
                                 '</Template></Font></Text>', "PartText"))
            with self.subTest(name):
                self.assertTrue(any(name in e.message for e in convert(xml)[1] if e.kind == "refused"))


if __name__ == "__main__":
    unittest.main()
