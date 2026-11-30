# SPDX-License-Identifier: GPL-3.0-or-later
"""Faces made for the tests, with pictures and a font made for the tests."""
import io

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from PIL import Image

from wff2asteroid import emit, report, source


def font(licence="This Font Software is licensed under the SIL Open Font License, Version 1.1."):
    """Every glyph a box of half an em; ascent 0.8, descent 0.2"""
    characters = [chr(c) for c in range(32, 127)] + list("°")
    names = [".notdef"] + [f"g{ord(c)}" for c in characters]
    pen = TTGlyphPen(None)
    for i, (x, y) in enumerate([(50, 0), (50, 700), (450, 700), (450, 0)]):
        (pen.lineTo if i else pen.moveTo)((x, y))
    pen.closePath()
    box, empty = pen.glyph(), TTGlyphPen(None).glyph()
    b = FontBuilder(1000, isTTF=True)
    b.setupGlyphOrder(names)
    b.setupCharacterMap({ord(c): f"g{ord(c)}" for c in characters})
    b.setupGlyf({n: empty if n == "g32" else box for n in names})
    b.setupHorizontalMetrics({n: (500, 50) for n in names})
    b.setupHorizontalHeader(ascent=800, descent=-200)
    b.setupNameTable({"familyName": "Test", "styleName": "Regular", "licenseDescription": licence})
    b.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    b.setupPost()
    out = io.BytesIO()
    b.save(out)
    return out.getvalue()


def picture(width, height, color):
    out = io.BytesIO()
    Image.new("RGBA", (width, height), color).save(out, "PNG")
    return out.getvalue()


def face(xml, **attributes):
    f = source.Face()
    f.xml = xml.encode()
    f.label = "Test"
    f.package = "test.face"
    f.images = {"white": (".png", picture(40, 40, "white")), "grey": (".png", picture(40, 40, "#808080")),
                "hand": (".png", picture(10, 100, "#ff0000")), "wide": (".png", picture(80, 40, "#00ff00"))}
    f.images["preview"] = (".png", picture(450, 450, "#102030"))
    f.preview = "preview"
    f.fonts = {"box": font()}
    f.strings = {"hello": {"": "Hello", "pl": "Cześć"}, "style": {"": "Style"}}
    for name, value in attributes.items():
        setattr(f, name, value)
    return f


def convert(xml, defaults=None, **attributes):
    """(files, entries of the report)"""
    r = report.Report()
    files = emit.Emitter(face(xml, **attributes), "test", r, defaults).emit()
    return files, r.entries


def watchface(scene, head=""):
    return f'<WatchFace width="450" height="450">{head}<Scene>{scene}</Scene></WatchFace>'


def part(body, tag="PartDraw", **attributes):
    values = {"x": 0, "y": 0, "width": 450, "height": 450, **attributes}
    return f"<{tag} {' '.join(f'{k}=\"{v}\"' for k, v in values.items())}>{body}</{tag}>"
