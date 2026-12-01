# SPDX-License-Identifier: GPL-3.0-or-later
"""ambient.json: the same picture as the face itself in ambient mode, and a reason where there is none."""
import io
import json
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageChops, ImageDraw

import facekit
from facekit import convert, part, watchface
from test_render import render

W, H = 40, 60
KEY = "/org/asteroidos/watchfaces/test/"
NAMES = ("h10", "h1", "m10", "m1")


def digit(n, size=(W, H), empty=False):
    picture = Image.new("RGBA", size)
    if not empty:
        draw = ImageDraw.Draw(picture)
        draw.rectangle((4, 4, size[0] - 5, size[1] - 5), outline="white", width=2)
        for i in range(n):
            draw.rectangle((8, 8 + i * 5, size[0] - 9, 10 + i * 5), fill="white")
    out = io.BytesIO()
    picture.save(out, "PNG")
    return ".png", out.getvalue()


IMAGES = {**{f"d{n}": digit(n) for n in range(10)}, "none": digit(0, empty=True), "colon": digit(0, (20, H)),
          "dial": (".png", facekit.picture(450, 100, "#204060")), "white": (".png", facekit.picture(40, 40, "white")),
          "hand": (".png", facekit.picture(10, 100, "white"))}


def font(name="f", pictures=None, colon="colon", width=W):
    characters = "".join(f'<Character name="{n}" resource="{(pictures or {}).get(n, f"d{n}")}" width="{width}" height="{H}"/>' for n in range(10))
    if colon:
        characters += f'<Character name=":" resource="{colon}" width="20" height="{H}"/>'
    return f'<BitmapFont name="{name}">{characters}</BitmapFont>'


def time(form="hh:mm", hours="24", family="f", color="#ffffff", align="CENTER", inner="", more="", x=0, y=0, w=450, h=H, size=H):
    return (f'<TimeText format="{form}" hourFormat="{hours}" align="{align}" x="{x}" y="{y}" width="{w}" height="{h}" {more}>'
            f'<BitmapFont family="{family}" size="{size}" color="{color}"/>{inner}</TimeText>')


def clock(*texts, y=195, more="", inner=""):
    return f'<DigitalClock x="0" y="{y}" width="450" height="{H}" {more}>{"".join(texts) or time()}{inner}</DigitalClock>'


def box(x, y, w, h, color="#000000", **kw):
    return part(f'<Rectangle x="{x}" y="{y}" width="{w}" height="{h}"><Fill color="{color}"/></Rectangle>', **kw)


def option(name, *values, kind="List"):
    inner = "".join(f'<ListOption id="{v}" displayName="{v}"/>' for v in values) if kind == "List" else ""
    default = values[0] if kind == "List" else "TRUE"
    return f'<{kind}Configuration id="{name}" displayName="{name}" defaultValue="{default}">{inner}</{kind}Configuration>'


def chosen(name, **contents):
    return (f'<ListConfiguration id="{name}">' + "".join(f'<ListOption id="{k.strip("_")}">{v}</ListOption>' for k, v in contents.items())
            + "</ListConfiguration>")


def condition(test, yes, no=""):
    default = f"<Default>{no}</Default>" if no else ""
    return (f'<Condition><Expressions><Expression name="e"><![CDATA[{test}]]></Expression></Expressions>'
            f'<Compare expression="e">{yes}</Compare>{default}</Condition>')


def face(content, options="", fonts=None, color="#000000"):
    head = (f"<UserConfigurations>{options}</UserConfigurations>" if options else "") + f"<BitmapFonts>{fonts or font()}</BitmapFonts>"
    return watchface(content, head).replace("<Scene>", f'<Scene backgroundColor="{color}">')


def dark(inner, tag="Group"):
    return (f'<{tag} name="g" x="0" y="0" width="450" height="450"><Variant mode="AMBIENT" target="alpha" value="0"/>{inner}</{tag}>')


def files_of(xml, **kw):
    files, entries = convert(xml, images={**IMAGES, **kw.pop("images", {})}, **kw)
    return files, entries


def reason(xml, **kw):
    """Why there is no file"""
    files, entries = files_of(xml, **kw)
    if "ambient.json" in files:
        raise AssertionError("there is one")
    assert not [f for f in files if f.startswith("ambient/")], files.keys()
    (note,) = [e for e in entries if e.kind == "note"]
    return note.message.removeprefix("no ambient.json for the display hardware: ")


def document(xml, **kw):
    files, entries = files_of(xml, **kw)
    said = [str(e) for e in entries if e.kind == "note"]
    if "ambient.json" not in files:
        raise AssertionError(said)
    return json.loads(files["ambient.json"]), files


def compose(doc, files, picture, hour, minute, hour12=False):
    """What the hardware shows"""
    if picture["background"].startswith("#"):
        out = Image.new("RGB", doc["size"], picture["background"])
    else:
        out = Image.open(io.BytesIO(files[picture["background"]]))
        assert out.mode == "RGB" and out.size == tuple(doc["size"])
    for c in picture["clocks"]:
        w, h = c["cell"]
        cells = Image.open(io.BytesIO(files[c["cells"]]))
        assert cells.mode == "RGBA" and cells.size == (10 * w, h)
        shown = (hour - 1) % 12 + 1 if c["hours"] == "12" or c["hours"] == "system" and hour12 else hour
        values = dict(zip(NAMES, (shown // 10, shown % 10, minute // 10, minute % 10)))
        for name in NAMES:
            if name not in c or name == "h10" and not values[name] and not c["leadingZero"]:
                continue
            cell = cells.crop((values[name] * w, 0, values[name] * w + w, h))
            out.paste(cell, tuple(c[name]), cell)
    return out


def choose(doc, conf):
    """As the launcher does"""
    values = {**doc["defaults"], **conf}
    return next(p for p in doc["pictures"] if all(values[k.removeprefix("option:")] == v for k, v in p["when"].items()))


def allowed(doc):
    """The keys and limits of version 1"""
    assert set(doc) == {"version", "size", "shift", "defaults", "pictures"} and doc["version"] == 1
    assert 0 <= doc["shift"] <= 10 and 1 <= len(doc["pictures"]) <= 32 and len(doc["defaults"]) <= 8
    for p in doc["pictures"]:
        assert set(p) == {"when", "background", "clocks"} and 1 <= len(p["clocks"]) <= 2 and len(p["when"]) <= 8
        assert all(re.fullmatch(r"option:[A-Za-z0-9_-]{1,64}", k) for k in p["when"]), p["when"]
        for c in p["clocks"]:
            assert set(c) - set(NAMES) == {"hours", "leadingZero", "cells", "cell"} and set(c) & set(NAMES)
            assert re.fullmatch(r"ambient/[a-z0-9]+\.png", c["cells"]) and all(8 <= s <= 200 for s in c["cell"])
            for n in set(c) & set(NAMES):
                for at, size, whole in zip(c[n], c["cell"], doc["size"]):
                    assert doc["shift"] <= at and at + size + doc["shift"] <= whole


ZEROS = font("zeros", {n: "none" for n in range(1, 10)})
OTHERS = font("others", {0: "none"}, colon="none")


def twelve(cover=None, above="others", below="zeros"):
    """12 hours without the leading zero: zeros, the first of them covered, then the other digits"""
    return (clock(time(hours="12", family=below)) + (box(135, 195, W, H) if cover is None else cover)
            + clock(time(hours="12", family=above)))


class SamePicture(unittest.TestCase):
    def same(self, xml, times, options=({},), more=None, images=None):
        """The file against the rendered face"""
        images = {**IMAGES, **(images or {})}
        doc, files = document(xml, images=images)
        allowed(doc)
        states, wanted = [], []
        for conf in options:
            picture = choose(doc, conf)
            for hour, minute in times:
                states.append({"time": f"2026-11-30T{hour:02}:{minute:02}:30", "ambient": True, "conf": {KEY + k: v for k, v in conf.items()}, **(more or {})})
                wanted.append(compose(doc, files, picture, hour, minute, (more or {}).get("hour12", False)))
        pictures, said, _ = render(xml, states, images=images)
        self.assertEqual(said, [])
        for found, want, state in zip(pictures, wanted, states):
            with self.subTest(state):
                self.assertEqual(ImageChops.difference(found, want).point(lambda v: v if v > 8 else 0).getbbox(), None)
        return doc, files

    def test_plain(self):
        doc, files = self.same(face(clock() + dark(box(0, 0, 450, 450, "#ffffff"))), [(0, 0), (9, 8), (20, 35), (23, 59)])
        self.assertEqual(len(doc["pictures"]), 1)
        (c,) = doc["pictures"][0]["clocks"]
        self.assertEqual((c["hours"], c["leadingZero"], c["cell"]), ("24", True, [W, H]))
        self.assertEqual([c[n] for n in NAMES], [[135, 195], [175, 195], [235, 195], [275, 195]])
        self.assertEqual(doc["shift"], 10)

    def test_without_leading_zero(self):
        doc, _ = self.same(face(twelve(), fonts=ZEROS + OTHERS), [(0, 5), (9, 8), (10, 8), (12, 0), (13, 10), (20, 35), (22, 0)])
        (c,) = doc["pictures"][0]["clocks"]
        self.assertEqual((c["hours"], c["leadingZero"]), ("12", False))

    def test_twelve_with_zero(self):
        self.same(face(clock(time(hours="12"))), [(0, 5), (9, 8), (12, 0), (13, 10)])

    def test_system(self):
        for hour12 in (False, True):
            doc, _ = self.same(face(clock(time(hours="SYNC_TO_DEVICE"))), [(0, 5), (9, 8), (20, 35)], more={"hour12": hour12})
        self.assertEqual(doc["pictures"][0]["clocks"][0]["hours"], "system")

    def test_options(self):
        xml = face(chosen("format", _24h=clock(time(color="#ff8000")), _12h=twelve()), option("format", "24h", "12h"), font() + ZEROS + OTHERS)
        doc, files = self.same(xml, [(9, 8), (20, 35)], ({}, {"format": "24h"}, {"format": "12h"}, {"format": "gone"}))
        self.assertEqual(doc["defaults"], {"format": "24h"})
        self.assertEqual([p["when"] for p in doc["pictures"]], [{"option:format": "12h"}, {}])

    def test_conditions_on_options(self):
        for test, shown in (('[CONFIGURATION.b] == "TRUE"', "TRUE"), ('[CONFIGURATION.b] != "TRUE"', "FALSE"),
                            ('[CONFIGURATION.b] == "TRUE" && [CONFIGURATION.l] != "y"', "TRUE"), ('!([CONFIGURATION.b] == "TRUE")', "FALSE"),
                            ('[CONFIGURATION.b] == "FALSE" || [CONFIGURATION.l] == "y"', None),
                            ('([CONFIGURATION.b] == "TRUE" ? 1 : 2) == 2', "FALSE")):
            with self.subTest(test):
                xml = face(condition(test, clock(time(color="#ff0000")), clock(time(color="#00ff00"))),
                           option("b", kind="Boolean") + option("l", "x", "y"))
                self.same(xml, [(20, 35)], [{"b": b, "l": v} for b in ("TRUE", "FALSE", "gone") for v in ("x", "y", "gone")])

    def test_boolean_configuration(self):
        xml = face('<BooleanConfiguration id="b"><BooleanOption id="TRUE">' + clock() + '</BooleanOption><BooleanOption id="FALSE">'
                   + clock(y=100) + "</BooleanOption></BooleanConfiguration>", option("b", kind="Boolean"))
        doc, _ = self.same(xml, [(20, 35)], [{"b": "TRUE"}, {"b": "FALSE"}, {"b": "gone"}])
        self.assertEqual(doc["defaults"], {"b": "TRUE"})

    def test_parts(self):
        """Hours and minutes apart, in the order and at the places of the face"""
        group = '<Group name="g" x="30" y="20" width="400" height="400">'
        for texts, clocks in (((time("hh", w=200), time("mm", x=220, w=200)), 1),
                              ((time("hh_10", x=20, w=W), time("hh_1", x=100, w=W, color="#ff0000")), 2),
                              ((time("mm_10", x=20, w=W), time("mm_1", x=100, w=W), time("hh", hours="12", x=200, w=200)), 2),
                              ((time(align="START", x=30), ), 1), ((time(align="END", w=400), ), 1)):
            with self.subTest(texts):
                doc, _ = self.same(face(group + clock(*texts, y=100) + "</Group>"), [(9, 8), (20, 35)])
                self.assertEqual(len(doc["pictures"][0]["clocks"]), clocks)

    def test_two_clocks(self):
        self.same(face(clock(y=100) + clock(time(color="#00ff00"), y=250)), [(20, 35)])
        doc, _ = self.same(face(clock(y=100) + clock(y=250)), [(20, 35)])
        self.assertEqual([sorted(set(c) & set(NAMES)) for c in doc["pictures"][0]["clocks"]], [sorted(NAMES)] * 2)

    def test_sizes_of_the_same(self):
        """One picture and one font in two sizes, and a font with and without its colon"""
        small = part('<Image resource="dial"/>', "PartImage", y=10, width=90, height=20)
        large = part('<Image resource="dial"/>', "PartImage", y=40, width=450, height=40)
        self.same(face(small + large + clock(y=100) + clock(time("hh", size=120, h=120), y=250)), [(20, 35)])
        self.same(face(clock(time("hh", size=120, h=120), y=100) + clock(time("mm"), y=250)), [(20, 35)])
        self.same(face(clock(time("hh", x=0, w=200), time("mm", x=0, w=200, y=100), y=100) + clock(y=300)), [(20, 35)])

    def test_tints_of_the_same(self):
        for tint in ('<Variant mode="AMBIENT" target="tintColor" value="#204060"/>', ""):
            pair = (part('<Image resource="white"/>' + tint, "PartImage", y=300, width=40, height=40, tintColor="#ffffff")
                    + part('<Image resource="white"/>', "PartImage", x=100, y=300, width=40, height=40, tintColor="#204060"))
            self.same(face(clock() + pair), [(20, 35)])

    def test_vertical_places(self):
        for align in ("TOP", "CENTER", "BOTTOM"):
            self.same(face(clock(time(h=100, more=f'verticalAlign="{align}"'))), [(20, 35)])

    def test_no_colon(self):
        spaced = time().replace('size="60"', 'size="60" letterSpacing="0.1"')
        self.same(face(clock(spaced), fonts=font(colon="")), [(20, 35)])

    def test_first_default_only(self):
        both = condition('[CONFIGURATION.l] == "y"', "", box(0, 300, 99, 9, "#ff0000")).replace(
            "</Condition>", "<Default>" + box(0, 330, 99, 9, "#00ff00") + "</Default></Condition>")
        self.same(face(clock() + both, option("l", "x", "y")), [(20, 35)])

    def test_rectangles_of_no_size(self):
        self.same(face(clock() + box(10, 10, 0, 9, "#ff0000") + box(10, 10, -20, 9, "#ff0000") + box(10, 10, 9, -1, "#ff0000")), [(20, 35)])

    def test_holes_in_a_picture(self):
        hole = Image.new("RGBA", (100, 100), "#ff0000")
        ImageDraw.Draw(hole).rectangle((20, 20, 70, 70), fill=(0, 0, 0, 0))
        out = io.BytesIO()
        hole.save(out, "PNG")
        image = part('<Image resource="hole"/>', "PartImage", y=300, width=100, height=100)
        self.same(face(box(0, 300, 99, 99, "#0000ff") + image + clock()), [(20, 35)], images={"hole": (".png", out.getvalue())})

    def test_scaled_picture(self):
        dial = part('<Image resource="dial"/>', "PartImage", y=300, width=90, height=20)
        self.same(face(dial + clock()), [(20, 35)])

    def test_tint_of_ambient_mode(self):
        tint = '<Variant mode="AMBIENT" target="tintColor" value="#ff8000"/>'
        self.same(face(clock() + part('<Image resource="white"/>' + tint, "PartImage", y=300, width=40, height=40, tintColor="#ffffff")), [(20, 35)])
        glyphs = time().replace('color="#ffffff"/>', 'color="#ffffff"><Variant mode="AMBIENT" target="color" value="#ff8000"/></BitmapFont>')
        self.same(face(clock(glyphs)), [(20, 35)])

    def test_spacing_size_and_margins(self):
        spaced = time().replace('size="60"', 'size="60" letterSpacing="0.1"')
        self.same(face(clock(spaced)), [(20, 35)])
        wide = font().replace(f'width="{W}"', f'width="{W}" marginLeft="4" marginRight="2"')
        self.same(face(clock(), fonts=wide), [(20, 35)])
        doc, files = document(face(clock(time(size=120, h=120)), fonts=font()))
        self.assertEqual(doc["pictures"][0]["clocks"][0]["cell"], [2 * W, 2 * H])

    def test_background(self):
        dial = part('<Image resource="dial"/>', "PartImage", y=20, height=100)
        doc, files = self.same(face(box(50, 300, 100, 40, "#604020") + dial + clock(), color="#100808"), [(20, 35)])
        self.assertTrue(doc["pictures"][0]["background"].endswith(".png"))
        doc, files = document(face(clock(time("hh")), color="#102030"))
        self.assertEqual(doc["pictures"][0]["background"], "#102030")

    def test_variants(self):
        """What has another place or colour in ambient mode"""
        inner = '<Variant mode="AMBIENT" target="y" value="100"/>'
        self.same(face(clock(inner=inner)), [(20, 35)])
        lit = box(50, 300, 100, 40, "#604020", alpha=0).replace("<Rectangle", '<Variant mode="AMBIENT" target="alpha" value="255"/><Rectangle')
        self.same(face(clock() + lit), [(20, 35)])
        tinted = part('<Image resource="white"/>', "PartImage", x=10, y=220, width=40, height=40, tintColor="#ff0000")
        self.same(face(clock() + tinted), [(20, 35)])
        moved = clock(time(more='alpha="0"', inner='<Variant mode="AMBIENT" target="alpha" value="255"/>'))
        self.same(face(moved + dark("".join([clock(y=300)]))), [(20, 35)])

    def test_wallpaper_is_not_seen(self):
        self.same(face(box(0, 0, 450, 450, "#101820") + clock()), [(20, 35)], more={"wallpaper": "light"})


class Options(unittest.TestCase):
    def test_one_that_changes_nothing(self):
        xml = face(clock() + chosen("seconds", ring=dark(box(0, 0, 9, 9)), digits="") + chosen("tint", a=box(0, 300, 9, 9, "#ff0000"), b=box(0, 300, 9, 9, "#ff0000")),
                   option("seconds", "ring", "digits") + option("tint", "a", "b"))
        doc, _ = document(xml)
        self.assertEqual((doc["defaults"], [p["when"] for p in doc["pictures"]]), ({}, [{}]))

    def test_one_of_two_matters(self):
        xml = face(chosen("a", x=clock(), y=clock()) + chosen("b", x=box(0, 300, 9, 9, "#ff0000"), y=""), option("a", "x", "y") + option("b", "x", "y"))
        doc, files = document(xml)
        self.assertEqual([p["when"] for p in doc["pictures"]], [{"option:b": "y"}, {}])
        self.assertEqual(len([f for f in files if f.startswith("ambient/")]), 3)

    def test_default_of_the_command_line(self):
        xml = face(chosen("f", a=clock(), b=clock(y=100)), option("f", "a", "b"))
        self.assertEqual(document(xml, defaults={"f": "b"})[0]["defaults"], {"f": "b"})

    def test_names_are_those_of_dconf(self):
        xml = face(chosen("a-b", x=clock(), y=clock(y=100)) + chosen("a_b", x="", y=box(0, 300, 9, 9, "#ff0000")), option("a-b", "x", "y") + option("a_b", "x", "y"))
        doc, files = document(xml)
        allowed(doc)
        for name in doc["defaults"]:
            self.assertIn(f"{KEY}{name}", files["test.qml"].decode())
        self.assertEqual(len(doc["defaults"]), 2)

    def test_as_many_as_there_may_be(self):
        colors = [f"#{n:02x}ff00" for n in range(33)]
        for n in (32, 33):
            values = [f"o{i}" for i in range(n)]
            xml = face(chosen("f", **{v: clock(time(color=c)) for v, c in zip(values, colors)}), option("f", *values))
            if n == 32:
                allowed(document(xml)[0])
            else:
                self.assertEqual(reason(xml), "more than 32 pictures")

    def test_too_many(self):
        nine = [f"o{i}" for i in range(9)]
        parts = "".join(chosen(n, x="", y=box(10 * i, 300, 9, 9, "#ff0000")) for i, n in enumerate(nine))
        self.assertEqual(reason(face(clock() + parts, "".join(option(n, "x", "y") for n in nine))), "more than 8 options")
        big = {f"v{i}": box(i, 300, 9, 9, "#ff0000") for i in range(20)}
        self.assertEqual(reason(face(clock() + chosen("a", **big) + chosen("b", **big), option("a", *big) + option("b", *big))), "too many options")

    def test_long_value(self):
        for n in (256, 257):
            xml = face(chosen("f", a=clock(), **{"b" * n: clock(y=100)}), option("f", "a", "b" * n))
            if n == 256:
                document(xml)
            else:
                self.assertEqual(reason(xml), "the name of an option is too long")


class Reasons(unittest.TestCase):
    def test_each(self):
        text = part('<Text><Font family="box" size="20">x</Font></Text>', "PartText")
        seconds = '<AnalogClock x="0" y="0" width="450" height="450"><HourHand resource="hand" x="0" y="0" width="10" height="100" pivotX="0.5" pivotY="0.5"/></AnalogClock>'
        slot = ('<ComplicationSlot slotId="1" x="0" y="0" width="90" height="90" supportedTypes="SHORT_TEXT"><BoundingBox x="0" y="0" width="9" height="9"/>'
                '<Complication type="SHORT_TEXT"/></ComplicationSlot>')
        outline = '<TimeText format="hh:mm" x="0" y="0" width="450" height="60"><Font family="box" size="20"/></TimeText>'
        for content, why in (
                ("", "no digital clock"), (box(0, 0, 9, 9, "#ff0000"), "no digital clock"), (dark(clock()), "no digital clock"),
                (clock() + text, "text in ambient mode"), (clock() + seconds, "an analog clock in ambient mode"), (clock() + slot, "a complication in ambient mode"),
                (clock(outline), "a clock in an outline font"), (clock(time("hh:mm:ss")), "a clock with the format hh:mm:ss"),
                (clock(time("h:mm")), "a clock with the format h:mm"), (clock(time("ss")), "a clock with the format ss"),
                (clock(more='alpha="128"'), "DigitalClock is translucent"), (clock(more='angle="10"'), "angle of DigitalClock"),
                (clock(more='scaleX="2"'), "scaleX of DigitalClock"), (clock(more='tintColor="#ff0000"'), "tintColor of DigitalClock"),
                (clock(time(more='alpha="128"')), "TimeText is translucent"), (clock(time(more='angle="10"')), "angle of TimeText"),
                (clock(time(color="#80ffffff")), "color of BitmapFont is not an opaque colour that stays"),
                (clock(inner='<Transform target="x" value="[MINUTE]"/>'), "x of DigitalClock changes"),
                (clock(time(inner='<Transform target="alpha" value="[MINUTE]"/>')), "alpha of TimeText changes"),
                (clock(inner='<Variant mode="AMBIENT" target="x" value="[MINUTE]"/>'), "x of DigitalClock is no plain number"),
                (clock(time(x=0.5)), "x of TimeText is not of whole pixels"), (clock(time(w=451)), "the place of a digit of TimeText is not of whole pixels"),
                (clock(time(size=61, h=61)), "a digit of Character is not of whole pixels"),
                (clock() + box(0, 0, 450, 450, "#000000"), "Rectangle over a clock"),
                (clock() + part('<Image resource="dial"/>', "PartImage", height=200), "PartImage over a clock"),
                (clock() + clock(), "digits that overlap"), (clock(time().replace('size="60"', 'size="60" letterSpacing="-0.1"')), "digits that overlap"),
                (clock(y=10) + clock(time(color="#ff0000"), y=100) + clock(time(color="#00ff00"), y=200), "more than two clocks"),
                (box(0, 0, 100, 50, "#ff0000", alpha=100) + clock(), "PartDraw is translucent"),
                (part('<Ellipse x="0" y="0" width="9" height="9"><Fill color="#ff0000"/></Ellipse>') + clock(), "Ellipse in ambient mode, other than a plain Rectangle"),
                (box(0, 0, 9, 9, "#80ff0000") + clock(), "color of Fill is not an opaque colour that stays"),
                (box(0, 0, 9, 9, "[CONFIGURATION.c.0]") + clock(), "color of Fill is not an opaque colour that stays"),
                (part('<Image resource="dial"/><Transform target="tintColor" value="[CONFIGURATION.c.0]"/>', "PartImage", tintColor="#ffffff", height=100) + clock(),
                 "tintColor of PartImage changes"),
                (condition("[MINUTE] > 30", box(0, 0, 9, 9, "#ff0000")) + clock(), "a Condition on other than options"),
                (condition("[CONFIGURATION.l] == 1", box(0, 0, 9, 9, "#ff0000")) + clock(), "a Condition that compares text with numbers"),
                (condition('[CONFIGURATION.c.0] == "#ffffff"', box(0, 0, 9, 9, "#ff0000")) + clock(), "it depends on c.0"),
                (condition('[CONFIGURATION.c] == "o"', box(0, 0, 9, 9, "#ff0000")) + clock(), "it depends on c"),
                (part('<Image resource="dial"/><ImageFilters><HsbFilter hueRotate="90"/></ImageFilters>', "PartImage", height=100) + clock(),
                 "a picture that changes or is filtered"),
                (part('<Gyro x="[ACCELEROMETER_X]"/><Rectangle x="0" y="0" width="9" height="9"><Fill color="#ff0000"/></Rectangle>') + clock(),
                 "Gyro or Localization of PartDraw"),
                (box(0, 0, 450, 450, "#808080") + clock(), "it lights 51 % of the screen"),
                (clock(time(align="START", x=-1)), "a digit outside of the face"),
                (clock(more='blendMode="SRC_OVER"') + part('<Image resource="dial"/>', "PartImage", height=100, blendMode="MULTIPLY"), "something of the face is refused"),
                (part("", "Group", name="m", renderMode="MASK") + clock(), "renderMode of Group")):
            with self.subTest(why):
                options = ('<ColorConfiguration id="c" displayName="c" defaultValue="o"><ColorOption id="o" colors="#ff0000"/></ColorConfiguration>'
                           + option("l", "x", "y"))
                self.assertEqual(reason(face(content, options)), why)

    def test_fonts(self):
        small = [font(width=W - 1 if n else W) for n in range(2)]
        mixed = small[0].replace('name="1" resource="d1" width="40"', 'name="1" resource="d1" width="30"')
        lacking = re.sub('<Character name="7"[^>]*>', "", font())
        for fonts, texts, why in ((mixed, (), "digits of different sizes"), (lacking, (), "a font without 7"),
                                  (font(), (time("hh", size=240, h=240),), "digits smaller than 8 or larger than 200 pixels"),
                                  (font(), (time("hh", size=6, h=6),), "digits smaller than 8 or larger than 200 pixels"),
                                  (font().replace('name=":"', 'name=":" marginLeft="400"'), (), "digits smaller than 8 or larger than 200 pixels"),
                                  (font().replace('name="3"', 'name="3" marginTop="10"'), (), "a digit larger than its place"),
                                  (font().replace(f'name="3" resource="d3" width="{W}"', f'name="3" resource="d3" width="{W}" marginLeft="-2" marginRight="2"'), (), "a digit larger than its place")):
            with self.subTest(why):
                self.assertEqual(reason(face(clock(*texts), fonts=fonts)), why)

    def test_broken_cover(self):
        """What is not exactly a clock without the leading zero is none"""
        for content, fonts in ((twelve(box(135, 195, W - 1, H)), None), (twelve(box(135, 195, W + 1, H)), None), (twelve(box(130, 195, W, H)), None),
                               (twelve(box(135, 195, W, H, "#010101")), None), (twelve(box(135, 195, W, H, alpha=0)), None),
                               (twelve(above="f"), None), (twelve(below="f"), None), (twelve(above="zeros", below="others"), None),
                               (twelve().replace('hourFormat="12"', 'hourFormat="24"'), None), (twelve().replace('hourFormat="12"', 'hourFormat="SYNC_TO_DEVICE"'), None),
                               (twelve().replace('hourFormat="12"', 'hourFormat="24"', 1), None), (twelve().replace('align="CENTER" x="0"', 'align="CENTER" x="2"', 1).replace('align="CENTER" x="2"', 'align="CENTER" x="-2"'), None),
                               (twelve(box(133, 190, W + 2, H + 10)).replace('align="CENTER" x="0" y="0"', 'align="CENTER" x="0" y="2"', 1), None),
                               (twelve() + box(135, 195, W, H), None)):
            with self.subTest(content):
                reason(face(content, fonts=(fonts or font() + ZEROS + OTHERS)))

    def test_size_of_the_face(self):
        for n in (199, 1025):
            xml = face(clock(time("hh", w=100))).replace('<WatchFace width="450" height="450"', f'<WatchFace width="{n}" height="{n}"')
            self.assertEqual(reason(xml), "a face smaller than 200 or larger than 1024")

    def test_what_is_never_seen_is_no_reason(self):
        for hidden in (chosen("l", x=dark(clock()), y=dark(box(0, 0, 9, 9))), dark(clock(time("ss"))), condition("[SECOND] > 30", dark(box(0, 0, 9, 9, "#ff0000"))),
                       condition("[SECOND] > 30", '<Group name="g" x="0" y="0" width="9" height="9">' + dark(box(0, 0, 9, 9)) + "</Group>"),
                       chosen("l", x=condition("[SECOND] > 30", dark(clock())), y=""), clock(time("ss", more='alpha="0"'))):
            with self.subTest(hidden):
                doc, _ = document(face(hidden + clock(), option("l", "x", "y")))
                self.assertEqual(doc["defaults"], {})

    def test_options_of_nothing(self):
        """Not asked for, so not counted"""
        names = [f"o{i}" for i in range(9)]
        parts = "".join(chosen(n, x=dark(box(0, 0, 9, 9)), y="") for n in names)
        document(face(clock() + parts, "".join(option(n, "x", "y") for n in names)))

    def test_shift_is_what_the_place_allows(self):
        for y, shift in ((0, 0), (4, 4), (10, 10), (383, 7), (390, 0)):
            self.assertEqual(document(face(clock(y=y)))[0]["shift"], shift)

    def test_luminance(self):
        files, entries = files_of(face(box(0, 300, 450, 100, "#ffffff") + clock(y=50)))
        self.assertIn("ambient.json", files)
        self.assertEqual([e.message for e in entries if e.kind == "note"], ["ambient mode lights 24 % of the screen"])

    def test_missing_pictures(self):
        """Refused in the face already"""
        self.assertEqual(reason(face(clock()), images={"d3": (".xml", b"<vector/>")}), "something of the face is refused")

    def test_refused_in_the_face(self):
        launch = box(0, 0, 9, 9, "#ff0000").replace("<Rectangle", '<Launch target="ALARM"/><Rectangle')
        for content in (launch + clock(), clock(inner="<Localization timeZone=\"UTC\"/>")):
            self.assertEqual(reason(face(content)), "something of the face is refused")

    def test_words(self):
        for name in ("12", "12:00", "1"):
            fonts = font().replace("</BitmapFont>", f'<Word name="{name}" resource="white" width="40" height="60"/></BitmapFont>')
            self.assertEqual(reason(face(clock(), fonts=fonts)), "a font with a Word of digits")
        for name in ("12", "12:00", ":0"):
            fonts = font().replace("</BitmapFont>", f'<Character name="{name}" resource="white" width="40" height="60"/></BitmapFont>')
            self.assertEqual(reason(face(clock(), fonts=fonts)), "a font with a Word of digits")
        document(face(clock(), fonts=font().replace("</BitmapFont>", '<Word name="AM" resource="white" width="40" height="60"/></BitmapFont>')))

    def test_tint_of_coloured_pictures(self):
        tint = '<Variant mode="AMBIENT" target="tintColor" value="#ff8000"/>'
        picture = part('<Image resource="dial"/>' + tint, "PartImage", height=100, tintColor="#ffffff")
        self.assertEqual(reason(face(clock() + picture)), "a tint for ambient mode on the coloured picture dial")
        glyphs = time().replace('color="#ffffff"/>', 'color="#ffffff"><Variant mode="AMBIENT" target="color" value="#ff8000"/></BitmapFont>')
        green = {"d3": (".png", facekit.picture(W, H, "#00ff00"))}
        self.assertEqual(reason(face(clock(glyphs)), images=green), "a tint for ambient mode on the coloured picture d3")

    def test_cover_over_another_clock(self):
        other = clock(time("mm", x=135, w=80), y=100)
        self.assertEqual(reason(face(other + twelve(box(135, 90, W, 170)), fonts=font() + ZEROS + OTHERS)), "a cover of another colour than its ground")

    def test_plain_tint_does_not_excuse_one_of_ambient_mode(self):
        plain = part('<Image resource="dial"/>', "PartImage", height=100, tintColor="#ff8000")
        changed = part('<Image resource="dial"/><Variant mode="AMBIENT" target="tintColor" value="#ff8000"/>', "PartImage", y=300, height=100, tintColor="#ffffff")
        self.assertEqual(reason(face(clock() + plain + changed)), "a tint for ambient mode on the coloured picture dial")

    def test_large_files(self):
        noise = Image.frombytes("RGB", (800, 800), random.Random(1).randbytes(800 * 800 * 3)).point(lambda v: v // 8 + 16 * (v % 2))
        out = io.BytesIO()
        noise.save(out, "PNG")
        xml = face(part('<Image resource="n"/>', "PartImage", width=800, height=800) + clock()).replace('<WatchFace width="450" height="450"', '<WatchFace width="800" height="800"')
        self.assertEqual(reason(xml, images={"n": (".png", out.getvalue())}), "a picture that is too large as a PNG")
        values = ["é" * 250 + str(i) for i in range(2)]
        names = [f"o{i}" for i in range(5)]
        parts = "".join(chosen(n, **{values[0]: "", values[1]: box(20 * i, 300, 9, 9, "#ff0000")}) for i, n in enumerate(names))
        self.assertEqual(reason(face(clock() + parts, "".join(option(n, *values) for n in names))), "an ambient.json that is too large")

    def test_kinds_of_pictures(self):
        out = io.BytesIO()
        Image.new("I;16", (40, 40), 20000).save(out, "PNG")
        picture = part('<Image resource="deep"/>', "PartImage", width=40, height=40)
        self.assertEqual(reason(face(clock() + picture), images={"deep": (".png", out.getvalue())}), "the kind of the picture deep")

    def test_much(self):
        """Neither memory nor time without end"""
        big = {f"b{i}": (".png", facekit.picture(4096, 4096, (i, 0, 0, 255))) for i in range(6)}
        parts = "".join(part(f'<Image resource="{n}"/>', "PartImage", height=100) for n in big)
        self.assertEqual(reason(face(clock() + parts), images=big), "too many pictures")
        sizes = "".join(part('<Image resource="white"/>', "PartImage", height=1000, width=1000 - i) for i in range(20))
        xml = face(sizes + clock()).replace('<WatchFace width="450" height="450"', '<WatchFace width="1000" height="1000"')
        self.assertEqual(reason(xml), "too many pictures")
        self.assertEqual(reason(face(clock() + part('<Image resource="white"/>', "PartImage", width=451, height=20))), "a picture of no size, or larger than the face")
        self.assertEqual(reason(face(clock() + box(0, 0, 1, 1, "#ff0000") * 64)), "too many things in ambient mode")
        noise = random.Random(1).randbytes(450 * 450 * 3)
        out = io.BytesIO()
        Image.frombytes("RGB", (450, 450), bytes(b >> 3 for b in noise)).save(out, "PNG")
        self.assertIn("ambient.json", files_of(face(part('<Image resource="n"/>', "PartImage") + clock()), images={"n": (".png", out.getvalue())})[0])


class CommandLine(unittest.TestCase):
    def run_it(self, xml, *more):
        with tempfile.TemporaryDirectory() as t:
            root = pathlib.Path(t, "p/src/main")
            for path, data in ((root / "res/raw/watchface.xml", xml.encode()),
                               *((root / f"res/drawable-nodpi/{n}.png", d) for n, (_, d) in IMAGES.items())):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            (root / "AndroidManifest.xml").write_text('<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="a.b"><application android:label="Test"/></manifest>')
            done = subprocess.run([sys.executable, "-m", "wff2asteroid", f"{t}/p", "-o", f"{t}/out", *more], capture_output=True, text=True)
            return done, [str(f.relative_to(f"{t}/out")) for f in pathlib.Path(t, "out").rglob("*") if "ambient" in str(f) and f.is_file()]

    def test_required(self):
        done, files = self.run_it(face(clock()), "--require-ambient-offload")
        self.assertEqual((done.returncode, len(files)), (0, 3), done.stderr)
        done, files = self.run_it(face(clock(time("ss"))), "--require-ambient-offload")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("no ambient.json: a clock with the format ss", done.stderr)
        self.assertEqual(files, [])
        done, files = self.run_it(face(clock(time("ss"))))
        self.assertEqual((done.returncode, files), (0, []))
        self.assertIn("note", done.stderr)


if __name__ == "__main__":
    unittest.main()
