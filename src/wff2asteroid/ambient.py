# SPDX-License-Identifier: GPL-3.0-or-later
"""ambient.json: what the display hardware of a watch can show in ambient mode, while the processor sleeps.

Written for a face whose ambient mode is one or two digital clocks in bitmap fonts on a background that stands still.
For every other face there is no file, and the reason is said.
"""
import hashlib
import io
import itertools
import json

from PIL import Image, ImageChops, ImageDraw, UnidentifiedImageError

from . import expr, ground

VERSION = 1
SHIFT = 10
MOST_PICTURES, MOST_OPTIONS, MOST_COMBINATIONS, MOST_TEXT = 32, 8, 128, 256
MOST_THINGS, MOST_READ, MOST_KEPT = 64, 1 << 26, 1 << 24
MOST_JSON, MOST_PNG = 1 << 16, 1 << 20
WARNED, REFUSED = 0.15, 0.25
FORMATS = {"hh:mm": ("h10", "h1", ":", "m10", "m1"), "hh": ("h10", "h1"), "mm": ("m10", "m1"), "hh_10": ("h10",), "hh_1": ("h1",),
           "mm_10": ("m10",), "mm_1": ("m1",)}
CONTAINERS = ("Group", "Condition", "ListConfiguration", "BooleanConfiguration")
BRANCHES = ("Compare", "Default", "ListOption", "BooleanOption")
PARTS = ("PartDraw", "PartImage", "PartText", "PartAnimatedImage", "AnalogClock", "DigitalClock", "ComplicationSlot")
PLAIN = {"angle": 0, "scaleX": 1, "scaleY": 1}


class Cannot(Exception):
    def __init__(self, node, reason):
        super().__init__(reason)
        self.line = node.line if node is not None else 0


def value(node, name, default=None):
    """An attribute as it is in ambient mode"""
    if ground.moving(node, name):
        raise Cannot(node, f"{name} of {node.tag} changes")
    found = node.attributes.get(name, default)
    for v in node.all("Variant"):
        if v.attributes.get("target") == name:
            found = v.attributes.get("value", "").strip()
    return found


def number(node, name, default=None):
    found = value(node, name, default)
    try:
        return ground.to_float(found)
    except (TypeError, ValueError):
        raise Cannot(node, f"{name} of {node.tag} is no plain number") from None


def whole(node, what, found):
    if abs(found - round(found)) > 0.01:
        raise Cannot(node, f"{what} of {node.tag} is not of whole pixels")
    return round(found)


def color(node, name="color", default=None):
    found = ground.rgb(value(node, name, default) or "")
    if found is None:
        raise Cannot(node, f"{name} of {node.tag} is not an opaque colour that stays")
    return found


def box(node, dx=0, dy=0):
    x, y, w, h = (whole(node, n, number(node, n)) for n in ("x", "y", "width", "height"))
    return x + dx, y + dy, w, h


def meet(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


class Options:
    """The chosen options, and which of them were asked for"""

    def __init__(self, emitter, chosen):
        self.emitter, self.chosen, self.asked = emitter, chosen, set()

    def get(self, name, node):
        c = self.emitter.configurations.get(name)
        if c is None or c["kind"] == "color":
            raise Cannot(node, f"it depends on {name}")
        self.asked.add(name)
        return self.chosen.get(name, c["default"])


def evaluate(e, options, node):
    """An expression of options only"""
    def go(e):
        if e.kind in ("number", "string"):
            return e.value
        if e.kind == "source" and e.value.startswith("CONFIGURATION."):
            return options.get(e.value.partition(".")[2], node)
        if e.kind == "unary" and e.value == "!":
            return not go(e.args[0])
        if e.kind == "choice":
            return go(e.args[1]) if go(e.args[0]) else go(e.args[2])
        if e.kind == "binary" and e.value in ("==", "!=", "&&", "||"):
            a = go(e.args[0])
            if e.value in ("&&", "||"):
                return a and go(e.args[1]) if e.value == "&&" else a or go(e.args[1])
            b = go(e.args[1])
            if type(a) is not type(b):
                raise Cannot(node, "a Condition that compares text with numbers")
            return (a == b) == (e.value == "==")
        raise Cannot(node, "a Condition on other than options")
    return go(e)


class Pictures:
    """The pictures of the face, each read once in a size and a colour"""

    def __init__(self, images):
        self.images = images
        self.kept, self.clocks = {}, {}
        self.read, self.pixels = 0, 0

    def get(self, resource, node, size, tint, only_grey):
        key = (resource, size, tint, only_grey)
        if key not in self.kept:
            self.kept[key] = self.load(resource, node, size, tint, only_grey)
        return self.kept[key]

    def load(self, resource, node, size, tint, only_grey):
        self.pixels += size[0] * size[1]
        if self.pixels > MOST_KEPT:
            raise Cannot(node, "too many pictures")
        found = self.images.get(resource.split("/")[-1])
        try:
            picture = Image.open(io.BytesIO(found[1] if found else b""))
            self.read += picture.width * picture.height
            if self.read > MOST_READ:
                raise Cannot(node, "too many pictures")
            if picture.mode not in ("1", "L", "LA", "P", "RGB", "RGBA"):
                raise Cannot(node, f"the kind of the picture {resource}")
            picture = picture.convert("RGBA")
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise Cannot(node, f"no picture {resource}") from None
        if only_grey and not grey(picture):
            raise Cannot(node, f"a tint for ambient mode on the coloured picture {resource}")
        if picture.size != size:
            # Larger as textures are
            larger = size[0] >= picture.width and size[1] >= picture.height
            picture = picture.resize(size, Image.BILINEAR if larger else Image.LANCZOS)
        return ImageChops.multiply(picture, Image.new("RGBA", size, (*tint, 255))) if tint else picture


def grey(picture):
    """Whether what can be seen of it is. A colour that changes is laid on as if it were."""
    red, green, blue, alpha = picture.split()
    far = ImageChops.lighter(ImageChops.difference(red, green), ImageChops.difference(green, blue))
    return ImageChops.multiply(far, alpha).getextrema()[1] <= 4


def varies(node, name):
    return any(v.attributes.get("target") == name for v in node.all("Variant"))


class Visible:
    """What is seen in ambient mode with some options: shapes, pictures and clocks, from below to above"""

    def __init__(self, emitter, scene, options, pictures):
        self.emitter, self.options, self.pictures = emitter, options, pictures
        self.things = []
        self.size = (emitter.width, emitter.height)
        self.background = color(scene, "backgroundColor", "#FF000000")
        self.children(scene, 0, 0)

    def children(self, node, dx, dy):
        for c in node.children:
            if c.tag in CONTAINERS + PARTS:
                self.node(c, dx, dy)

    def node(self, node, dx, dy):
        if node.tag in ("ListConfiguration", "BooleanConfiguration"):
            if not any(self.shows(o) for o in node.children):
                return
            chosen = self.options.get(node.attributes.get("id"), node)
            for o in node.all("ListOption", "BooleanOption"):
                if (o.attributes["id"].upper() if o.tag == "BooleanOption" else o.attributes["id"]) == chosen:
                    self.children(o, dx, dy)
                    return
            return
        if node.tag == "Condition":
            self.condition(node, dx, dy)
            return
        if node.attributes.get("renderMode", "SOURCE") != "SOURCE":
            raise Cannot(node, f"renderMode of {node.tag}")
        if not self.seen(node):
            return
        for name, plain in PLAIN.items():
            if number(node, name, str(plain)) != plain:
                raise Cannot(node, f"{name} of {node.tag}")
        if node.attributes.get("blendMode", "SRC_OVER") != "SRC_OVER":
            raise Cannot(node, f"blendMode of {node.tag}")
        if node.all("Gyro", "Localization"):
            raise Cannot(node, f"Gyro or Localization of {node.tag}")
        if node.tag != "PartImage" and value(node, "tintColor"):
            raise Cannot(node, f"tintColor of {node.tag}")
        if node.tag == "Group":
            x, y, _, _ = box(node, dx, dy)
            self.children(node, x, y)
        elif node.tag == "PartDraw":
            self.shapes(node, *box(node, dx, dy)[:2])
        elif node.tag == "PartImage":
            self.picture(node, box(node, dx, dy))
        elif node.tag == "DigitalClock":
            x, y, _, _ = box(node, dx, dy)
            for t in node.all("TimeText"):
                if self.seen(t):
                    self.add(*self.clock(t, x, y))
        else:
            what = {"PartText": "text", "AnalogClock": "an analog clock", "ComplicationSlot": "a complication",
                    "PartAnimatedImage": "an animated picture"}[node.tag]
            raise Cannot(node, f"{what} in ambient mode")

    def seen(self, node):
        alpha = number(node, "alpha", "255")
        if 0 < alpha < 255:
            raise Cannot(node, f"{node.tag} is translucent")
        return alpha > 0

    def condition(self, node, dx, dy):
        if not any(self.shows(c) for c in node.children):
            return
        tests = {x.attributes.get("name"): x for e in node.all("Expressions") for x in e.all("Expression")}
        for c in node.all("Compare"):
            test = tests[c.attributes["expression"]]
            if evaluate(expr.parse(test.text), self.options, test):
                self.children(c, dx, dy)
                return
        for d in node.all("Default")[:1]:
            self.children(d, dx, dy)

    def add(self, *thing):
        if len(self.things) >= MOST_THINGS:
            raise Cannot(thing[1], "too many things in ambient mode")
        self.things.append(thing)

    def shows(self, node):
        """Whether anything of it could be seen, whatever the options and the data"""
        if node.tag in CONTAINERS + BRANCHES:
            return not self.emitter.unseen_in_ambient(node) and any(self.shows(c) for c in node.children)
        return node.tag in PARTS and not self.emitter.unseen_in_ambient(node)

    def shapes(self, node, dx, dy):
        for s in node.children:
            if s.tag in ("Variant", "Reference", "ScreenReader", "Launch"):
                continue
            fill = s.first("Fill")
            if s.tag != "Rectangle" or [c.tag for c in s.children] != ["Fill"] or fill.children:
                raise Cannot(s, f"{s.tag} in ambient mode, other than a plain Rectangle")
            place, fill = box(s, dx, dy), color(fill)
            if place[2] > 0 and place[3] > 0:
                self.add("rectangle", s, place, fill)

    def picture(self, node, place):
        image = node.first("Image")
        if image is None or node.all("ImageFilters") or image.attributes.get("resource", "").startswith("["):
            raise Cannot(node, "a picture that changes or is filtered")
        tint = color(node, "tintColor") if value(node, "tintColor") else None
        if not (0 < place[2] <= self.size[0] and 0 < place[3] <= self.size[1]):
            raise Cannot(node, "a picture of no size, or larger than the face")
        self.add("picture", node, place, (image.attributes.get("resource", ""), image, place[2:], tint, varies(node, "tintColor")))

    def clock(self, node, dx, dy):
        e = self.emitter
        font = node.first("BitmapFont")
        if font is None:
            raise Cannot(node, "a clock in an outline font")
        fmt = node.attributes.get("format", "")
        if fmt not in FORMATS:
            raise Cannot(node, f"a clock with the format {fmt}")
        for name in PLAIN:
            if number(node, name, str(PLAIN[name])) != PLAIN[name]:
                raise Cannot(node, f"{name} of TimeText")
        if value(node, "tintColor"):
            raise Cannot(node, "tintColor of TimeText")
        x, y, w, h = box(node, dx, dy)
        size, tint = number(font, "size"), color(font, default="#FFFFFF")
        cells = self.cells(font, size)
        spacing = number(font, "letterSpacing", "0") * size
        # What has no width is not there, as in a Row
        parts = [p for p in FORMATS[fmt] if p != ":" or cells[p][0]]
        widths = [cells[p if p == ":" else "0"][0] for p in parts]
        total = sum(widths) + spacing * (len(parts) - 1)
        left = {"START": 0, "END": w - total}.get(node.attributes.get("align", "CENTER"), (w - total) / 2)
        height = cells["0"][1]
        top = {"TOP": 0, "BOTTOM": h - height}.get(node.attributes.get("verticalAlign", "CENTER"), (h - height) / 2)
        places, at = {}, left
        for p, width in zip(parts, widths):
            places[p] = (whole(node, "the place of a digit", x + at), whole(node, "the place of a digit", y + top), width, height)
            at += width + spacing
        key = (font.attributes.get("family"), size, tint, varies(font, "color"), ":" in parts)
        if key not in self.pictures.clocks:
            self.pictures.clocks[key] = {c: self.glyph(cells[c], tint, key[3]) for c in "0123456789" + (":" if ":" in parts else "")}
        pictures = self.pictures.clocks[key]
        hours = {"12": "12", "24": "24"}.get(node.attributes.get("hourFormat", "SYNC_TO_DEVICE"), "system")
        return ("clock", node, places, {"hours": hours, "zero": True, "pictures": pictures, "font": font})

    def cells(self, font, size):
        """{character: (width, height, picture resource, its place and size in the cell, node)} in pixels"""
        e, out = self.emitter, {}
        found = e.bitmap_fonts.get(font.attributes.get("family"))
        if found is None:
            raise Cannot(font, "a font that is not there")
        for c in found["node"].all("Character"):
            name = c.attributes.get("name")
            if name not in "0123456789:" or len(name) != 1:
                continue
            w, h = number(c, "width"), number(c, "height")
            if h <= 0:
                raise Cannot(c, "a character without height")
            left, top, right = (number(c, n, "0") for n in ("marginLeft", "marginTop", "marginRight"))
            scale = size / h
            place = [whole(c, "a digit", v * scale) for v in (left, top, w, h)]
            out[name] = (whole(c, "a digit", (w + left + right) * scale), whole(c, "a digit", size), c.attributes.get("resource", ""), place, c)
        if any(set(w.attributes.get("name", "")) <= set("0123456789:") for w in found["node"].all("Character", "Word")
               if w.tag == "Word" or len(w.attributes.get("name", "")) > 1):
            raise Cannot(font, "a font with a Word of digits")
        missing = [d for d in "0123456789" if d not in out]
        if missing:
            raise Cannot(font, f"a font without {missing[0]}")
        if len({out[d][:2] for d in "0123456789"}) > 1:
            raise Cannot(font, "digits of different sizes")
        if ":" not in out:
            out[":"] = (0, out["0"][1], "", [0, 0, 0, 0], font)
        if not (8 <= out["0"][0] <= 200 and 8 <= out["0"][1] <= 200) or out[":"][0] > 200 or out[":"][1] != out["0"][1]:
            raise Cannot(font, "digits smaller than 8 or larger than 200 pixels")
        return out

    def glyph(self, cell, tint, only_grey):
        width, height, resource, (x, y, w, h), node = cell
        picture = Image.new("RGBA", (max(1, width), height))
        if not resource or not width:
            return picture
        if w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > width or y + h > height:
            raise Cannot(node, "a digit larger than its place")
        picture.paste(self.pictures.get(resource, node, (w, h), tint, only_grey), (x, y))
        return picture


def empty(picture):
    return picture.getchannel("A").getextrema()[1] == 0


def one_of_two(things):
    """A clock of two, one of which has the zeros only, with a rectangle between them over the first digit of the hour:
    a clock without the leading zero"""
    out, i = [], 0
    while i < len(things):
        three = things[i:i + 3]
        if [t[0] for t in three] == ["clock", "rectangle", "clock"]:
            joined = join(*three)
            if joined:
                out.append(joined)
                i += 3
                continue
        out.append(things[i])
        i += 1
    return out


def join(below, cover, above):
    a, b = below[3], above[3]
    places = below[2]
    if places != above[2] or "h10" not in places or a["hours"] != "12" or b["hours"] != "12" or set(a["pictures"]) != set(b["pictures"]):
        return None
    x, y, w, h = places["h10"]
    cx, cy, cw, ch = cover[2]
    if not (cx <= x and cy <= y and cx + cw >= x + w and cy + ch >= y + h):
        return None
    if any(meet(cover[2], place) for p, place in places.items() if p != "h10"):
        return None
    if not empty(b["pictures"]["0"]) or empty(a["pictures"]["0"]):
        return None
    pictures = {}
    for c, first in a["pictures"].items():
        second = b["pictures"][c]
        # No character is in both
        if not empty(first) and not empty(second):
            return None
        pictures[c] = second if empty(first) else first
    return ("clock", above[1], places, {"hours": "12", "zero": False, "pictures": pictures, "font": b["font"], "cover": cover})


def flatten(visible):
    """(background, clocks, luminance) of what is seen"""
    width, height = visible.size
    things = one_of_two(visible.things)
    background = Image.new("RGB", (width, height), visible.background)
    drawn, clocks, lit = False, [], []
    if not any(t[0] == "clock" for t in things):
        raise Cannot(None, "no digital clock")
    for kind, node, place, what in things:
        if kind != "clock":
            if any(meet(place, p) for p in lit):
                raise Cannot(node, f"{node.tag} over a clock")
            if kind == "rectangle":
                ImageDraw.Draw(background).rectangle((place[0], place[1], place[0] + place[2] - 1, place[1] + place[3] - 1), fill=what)
            else:
                picture = visible.pictures.get(*what)
                background.paste(picture, place[:2], picture)
            drawn = True
            continue
        if "cover" in what:
            # It hides the zero only, on a ground of its own colour
            x, y, w, h = what["cover"][2]
            if any(meet(what["cover"][2], p) for p in lit) or background.crop((x, y, x + w, y + h)).getcolors(1) != [(w * h, what["cover"][3])]:
                raise Cannot(node, "a cover of another colour than its ground")
        boxes = [p for p in place.values() if p[2]]
        if any(meet(p, q) for p, q in itertools.combinations(boxes, 2)) or any(meet(p, q) for p in boxes for q in lit):
            raise Cannot(node, "digits that overlap")
        if ":" in place and place[":"][2]:
            background.paste(what["pictures"][":"], place[":"][:2], what["pictures"][":"])
            drawn = True
        lit += boxes
        cells = strip(what["pictures"])
        cell = list(place[next(p for p in place if p != ":")][2:])
        digits = {p: list(v[:2]) for p, v in place.items() if p != ":"}
        for c in clocks:
            if (c["hours"], c["leadingZero"], c["cells"], c["cell"]) == (what["hours"], what["zero"], cells, cell) and not set(c["digits"]) & set(digits):
                c["digits"].update(digits)
                break
        else:
            clocks.append({"hours": what["hours"], "leadingZero": what["zero"], "cells": cells, "cell": cell, "digits": digits, "node": node})
    if len(clocks) > 2:
        raise Cannot(clocks[2]["node"], "more than two clocks")
    bright = luminance(background, clocks)
    if bright > REFUSED:
        raise Cannot(None, f"it lights {round(bright * 100)} % of the screen")
    return background if drawn else None, clocks, bright


def strip(pictures):
    w, h = pictures["0"].size
    out = Image.new("RGBA", (10 * w, h))
    for d in range(10):
        out.paste(pictures[str(d)], (d * w, 0))
    return png(out)


def png(picture):
    out = io.BytesIO()
    picture.save(out, "PNG", optimize=True)
    return out.getvalue()


def luminance(background, clocks):
    everything = background.copy()
    for c in clocks:
        w, h = c["cell"]
        eight = Image.open(io.BytesIO(c["cells"])).crop((8 * w, 0, 9 * w, h))
        for x, y in c["digits"].values():
            everything.paste(eight, (x, y), eight)
    total = sum(sum(i * n for i, n in enumerate(channel.histogram())) for channel in everything.split())
    return total / (3 * 255 * everything.width * everything.height)


def combinations(emitter, scene, pictures):
    """[(options, Visible)] for all options that matter, and their names"""
    names = []
    while True:
        if len(names) > MOST_OPTIONS:
            raise Cannot(scene, f"more than {MOST_OPTIONS} options")
        choices = [[o for o, _ in emitter.configurations[n]["options"]] for n in names]
        found, asked = [], set()
        count = 1
        for c in choices:
            count *= len(c)
        if count > MOST_COMBINATIONS:
            raise Cannot(scene, "too many options")
        for values in itertools.product(*choices):
            options = Options(emitter, dict(zip(names, values)))
            found.append((dict(zip(names, values)), Visible(emitter, scene, options, pictures)))
            asked |= options.asked
        new = sorted(asked - set(names))
        if not new:
            return names, found
        names += new


def build(emitter, scene):
    """{path below <name>/: bytes}; Cannot, if there is nothing to be written"""
    width, height = emitter.width, emitter.height
    if emitter.report.refusals:
        raise Cannot(scene, "something of the face is refused")
    if not (200 <= width <= 1024 and 200 <= height <= 1024):
        raise Cannot(scene, "a face smaller than 200 or larger than 1024")
    names, found = combinations(emitter, scene, Pictures(emitter.face.images))
    files, names_of, backgrounds = {}, {}, {}
    pictures, shift, brightest = [], SHIFT, 0

    def file(data, name):
        if len(data) > MOST_PNG:
            raise Cannot(scene, "a picture that is too large as a PNG")
        if data not in names_of:
            names_of[data] = f"ambient/{name}{len(names_of)}.png"
            files[names_of[data]] = data
        return names_of[data]

    def background_file(picture):
        key = hashlib.sha256(picture.tobytes()).digest()
        if key not in backgrounds:
            # As many pictures are left whatever options change nothing
            if len(backgrounds) >= MOST_PICTURES:
                raise Cannot(scene, f"more than {MOST_PICTURES} pictures")
            backgrounds[key] = file(png(picture), "background")
        return backgrounds[key]

    for options, visible in found:
        background, clocks, bright = flatten(visible)
        brightest = max(brightest, bright)
        picture = {"background": "#%02x%02x%02x" % visible.background if background is None else background_file(background), "clocks": []}
        for c in clocks:
            w, h = c["cell"]
            for x, y in c["digits"].values():
                shift = min(shift, x, y, width - x - w, height - y - h)
            if shift < 0:
                raise Cannot(c["node"], "a digit outside of the face")
            picture["clocks"].append({"hours": c["hours"], "leadingZero": c["leadingZero"], "cells": file(c["cells"], "digits"), "cell": c["cell"],
                                      **c["digits"]})
        pictures.append((options, picture))
    # Options that change nothing here
    for name in list(names):
        groups = {}
        for options, picture in pictures:
            groups.setdefault(tuple((k, v) for k, v in options.items() if k != name), []).append(picture)
        if all(all(p == g[0] for p in g) for g in groups.values()):
            names.remove(name)
            pictures = [(dict(k), g[0]) for k, g in groups.items()]
    if len(pictures) > MOST_PICTURES:
        raise Cannot(scene, f"more than {MOST_PICTURES} pictures")

    if any(len(v.encode("utf-16-le")) > 2 * MOST_TEXT for options, _ in pictures for v in options.values()):
        raise Cannot(scene, "the name of an option is too long")

    def key(name):
        return emitter.ident("cfg", name)
    used = {p["background"] for _, p in pictures} | {c["cells"] for _, p in pictures for c in p["clocks"]}
    files = {path: data for path, data in files.items() if path in used}
    default = {n: emitter.configurations[n]["default"] for n in names}
    # What differs from the default comes first. The last one has no conditions, as a face does with an option it does not know.
    found = [({n: v for n, v in options.items() if v != default[n]}, picture) for options, picture in pictures]
    found.sort(key=lambda f: -len(f[0]))
    document = {"version": VERSION, "size": [width, height], "shift": shift, "defaults": {key(n): v for n, v in default.items()},
                "pictures": [{"when": {f"option:{key(n)}": v for n, v in when.items()}, **picture} for when, picture in found]}
    files["ambient.json"] = (json.dumps(document, indent=1) + "\n").encode()
    if len(files["ambient.json"]) > MOST_JSON:
        raise Cannot(scene, "an ambient.json that is too large")
    return files, brightest
