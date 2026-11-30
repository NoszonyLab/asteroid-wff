# SPDX-License-Identifier: GPL-3.0-or-later
"""What of a face is its background, and what relies on it.

AsteroidOS draws the wallpaper behind its faces. A face of Wear OS has a ground of its own, and may hide things by
painting over them in the colour of that ground.
"""
import io
import math
import re

from PIL import Image, UnidentifiedImageError

from . import expr, sources
from .tree import to_float

HEX = re.compile(r"#([0-9A-Fa-f]{2})?([0-9A-Fa-f]{6})")
SHAPES = ("Rectangle", "RoundRectangle", "Ellipse")
# Of the area of the face: less is not there to hide something
LEAST = 0.005
LARGEST_ICON = 200
MOST_BETWEEN = 0.25
NEAR = 8


def rgb(color):
    """(r, g, b) of an opaque constant colour, else None"""
    match = HEX.fullmatch(color.strip())
    if not match or (match[1] or "ff").lower() != "ff":
        return None
    return tuple(int(match[2][i:i + 2], 16) for i in (0, 2, 4))


def number(node, name, default=None):
    try:
        return to_float(node.attributes.get(name, default))
    except (TypeError, ValueError):
        return None


def box(node):
    values = [number(node, n) for n in ("x", "y", "width", "height")]
    return None if None in values else values


def covers(b, width, height):
    return b is not None and b[0] <= 0 and b[1] <= 0 and b[0] + b[2] >= width and b[1] + b[3] >= height


def plain_part(node):
    return (number(node, "angle", "0") == 0 and number(node, "scaleX", "1") == 1 and number(node, "scaleY", "1") == 1
            and node.attributes.get("renderMode", "SOURCE") == "SOURCE" and "tintColor" not in node.attributes
            and node.attributes.get("blendMode", "SRC_OVER") == "SRC_OVER" and not node.all("Transform", "Gyro"))


def opaque(data):
    """Whether a picture covers (nearly) all of a round face"""
    try:
        picture = Image.open(io.BytesIO(data))
        if max(picture.size) > 4096:
            return False
        alpha = picture.convert("RGBA").resize((64, 64)).getchannel("A").tobytes()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return False
    inside = [alpha[y * 64 + x] for y in range(64) for x in range(64) if (x - 31.5) ** 2 + (y - 31.5) ** 2 < 900]
    return sum(1 for a in inside if a > 250) >= 0.95 * len(inside)


def kind(node, width, height, images):
    """"plain" or "picture" if the node is a ground of the whole face, else None"""
    if node.tag not in ("PartDraw", "PartImage") or not plain_part(node) or number(node, "alpha", "255") != 255:
        return None
    place = box(node)
    if place is None:
        return None
    if node.tag == "PartImage":
        image = node.first("Image")
        name = image.attributes.get("resource", "").split("/")[-1] if image is not None else ""
        return "picture" if covers(place, width, height) and name in images and opaque(images[name][1]) else None
    shapes = [c for c in node.children if c.tag not in ("Variant", "Reference", "ScreenReader")]
    if len(shapes) != 1 or shapes[0].tag not in SHAPES or [c.tag for c in shapes[0].children] != ["Fill"]:
        return None
    inner = box(shapes[0])
    if inner is None or not covers([place[0] + inner[0], place[1] + inner[1], inner[2], inner[3]], width, height):
        return None
    fill = shapes[0].children[0]
    if not fill.children:
        color = fill.attributes.get("color", "")
        return "plain" if color.startswith("[") or rgb(color) else None
    return "picture"


def never_bright(node):
    """Whether it cannot be seen with the display on"""
    return node.attributes.get("alpha", "255").strip() == "0" and not any(
        t.attributes.get("target") == "alpha" for t in node.all("Transform"))


def is_ground(color, ground):
    """ground is a colour of three numbers, or the text of a source"""
    if isinstance(ground, str):
        return color.strip() == ground
    value = rgb(color)
    return value is not None and max(abs(v - g) for v, g in zip(value, ground)) <= NEAR


def moving(node, *targets):
    return [t for t in node.all("Transform") if t.attributes.get("target") in targets]


def hides(paint, ground):
    """Whether a Fill or Stroke may have the colour of the ground"""
    if [c for c in paint.children if c.tag.endswith("Gradient")]:
        return False
    return is_ground(paint.attributes.get("color", ""), ground) or any(
        is_ground(t.attributes.get("value", ""), ground) for t in moving(paint, "color"))


def mostly_ground(data, ground):
    """Whether a picture is hardly more than a piece of the ground"""
    try:
        picture = Image.open(io.BytesIO(data))
        if max(picture.size) > 4096 or isinstance(ground, str):
            return False
        raw = picture.convert("RGBA").resize((32, 32)).tobytes()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return False
    pixels = [raw[i:i + 4] for i in range(0, len(raw), 4)]
    return sum(1 for p in pixels if p[3] > 250 and max(abs(p[i] - ground[i]) for i in range(3)) <= NEAR) > 0.8 * len(pixels)


def hiding(node, ground, area, images):
    """What is there below node to hide something, in the colour of the ground"""
    if never_bright(node):
        return
    if node.tag == "PartImage":
        image, b = node.first("Image"), box(node)
        name = image.attributes.get("resource", "").split("/")[-1] if image is not None else ""
        if name in images and b and b[2] * b[3] >= LEAST * area and mostly_ground(images[name][1], ground):
            yield node
    for c in node.children:
        if c.tag in SHAPES:
            b = box(c)
            large = b and (b[2] * b[3] >= LEAST * area or moving(c, "width", "height"))
            if large and any(hides(fill, ground) for fill in c.all("Fill")):
                yield c
        if c.tag in SHAPES + ("Arc", "Line"):
            for stroke in c.all("Stroke"):
                if hides(stroke, ground) and ((number(stroke, "thickness") or 0) >= 4 or moving(stroke, "thickness")):
                    yield c
        yield from hiding(c, ground, area, images)


# --- What lies on nothing but the ground -----------------------------------------

EVERYWHERE = ("ring", 0, 0, 0, math.inf)


def distances(b, cx, cy):
    """Least and most distance of a box (x0, y0, x1, y1) from a point"""
    dx, dy = max(b[0] - cx, 0, cx - b[2]), max(b[1] - cy, 0, cy - b[3])
    return math.hypot(dx, dy), max(math.hypot(x - cx, y - cy) for x in (b[0], b[2]) for y in (b[1], b[3]))


def meet(a, b):
    if a[0] == "ring" and b[0] == "ring":
        return True
    if a[0] == "ring":
        a, b = b, a
    if b[0] == "box":
        return a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]
    near, far = distances(a[1:], b[1], b[2])
    return near < b[4] and far > b[3]


def moved(region, dx, dy):
    return region[:1] + (region[1] + dx, region[2] + dy) + (region[3:] if region[0] == "ring" else (region[3] + dx, region[4] + dy))


def turned(region, cx, cy):
    if region[0] == "ring":
        return region if abs(region[1] - cx) < 0.01 and abs(region[2] - cy) < 0.01 else EVERYWHERE
    return ("ring", cx, cy, *distances(region[1:], cx, cy))


def shape_regions(shape):
    stroke = max([number(s, "thickness") or 0 for s in shape.all("Stroke", "WeightedStroke")] or [0]) / 2
    if moving(shape, "x", "y", "width", "height", "centerX", "centerY", "startX", "startY", "endX", "endY") or any(
            moving(s, "thickness") for s in shape.children):
        return [EVERYWHERE]
    if shape.tag == "Arc":
        cx, cy, w, h = (number(shape, n) for n in ("centerX", "centerY", "width", "height"))
        if None in (cx, cy, w, h):
            return [EVERYWHERE]
        return [("ring", cx, cy, max(0, min(w, h) / 2 - stroke - 1), max(w, h) / 2 + stroke + 1)]
    if shape.tag == "Line":
        v = [number(shape, n) for n in ("startX", "startY", "endX", "endY")]
        b = None if None in v else [min(v[0], v[2]), min(v[1], v[3]), abs(v[0] - v[2]), abs(v[1] - v[3])]
    else:
        b = box(shape)
    return [EVERYWHERE] if b is None else [("box", b[0] - stroke, b[1] - stroke, b[0] + b[2] + stroke, b[1] + b[3] + stroke)]


def text_regions(node, strings, bitmap_fonts):
    """Of a PartText or TimeText in its own coordinates: text that is not shortened goes on beyond its box"""
    b = box(node)
    if b is None:
        return [EVERYWHERE]
    circular, text = node.first("TextCircular"), node.first("Text")
    fonts = [f for f in node.walk() if f.tag in ("Font", "BitmapFont")]
    sizes = [number(f, "size") for f in fonts]
    if None in sizes or any(moving(f, "size") for f in fonts):
        return [EVERYWHERE]
    size = max(sizes or [0])
    if circular is not None:
        cx, cy, w, h = (number(circular, n) for n in ("centerX", "centerY", "width", "height"))
        return [EVERYWHERE] if None in (cx, cy, w, h) else [("ring", cx, cy, max(0, min(w, h) / 2 - size), max(w, h) / 2 + size)]
    if text is not None and (number(text, "maxLines", "1") != 1):
        return [EVERYWHERE]
    short = text is not None and len(fonts) == 1 and fonts[0].tag == "Font" and any(
        text.attributes.get(a, "").upper() == "TRUE" for a in ("ellipsis", "isAutoSize"))
    holder = node if text is None else text
    # The time is digits, which are lower than a line
    height = size * (1.2 if node.tag == "TimeText" else 1.3)
    y0, y1 = min(0, b[3] - height), max(b[3], height)
    if holder.attributes.get("verticalAlign", "CENTER") == "CENTER":
        y0, y1 = b[3] / 2 - height / 2, b[3] / 2 + height / 2
    if short:
        return [("box", 0, y0, b[2], y1)]
    width = longest(node, fonts, strings, bitmap_fonts)
    x0 = {"START": 0, "END": b[2] - width}.get(holder.attributes.get("align", "CENTER"), (b[2] - width) / 2)
    return [("box", min(0, x0), y0, max(b[2], x0 + width), y1)]


def short_number(e):
    """Whether an expression is a source of short numbers, or a choice of such"""
    if e.kind == "choice":
        return short_number(e.args[1]) and short_number(e.args[2])
    return (e.kind == "source" and sources.canonical(e.value)[0] in sources.NUMBERS
            or e.kind == "number" and e.value == int(e.value) and e.value < 100000)


def longest(node, fonts, strings, bitmap_fonts):
    """Width that the text of numbers can have at most, or more than the screen for other text"""
    if node.tag == "TimeText":
        return max([(number(f, "size") or 0) * 10 for f in fonts] or [0])
    total = 0
    for f in fonts:
        glyphs = 0
        for n in f.walk():
            texts = [c.strip("\n ") for c in n.content if isinstance(c, str)]
            if n.tag in ("InlineImage", "Reference") or any(t in strings or t.startswith("@") for t in texts):
                return 4096
            glyphs += sum(len(t.replace("%s", "").replace("%d", "")) for t in texts)
            if n.tag == "Template" and "%" in "".join(texts).replace("%s", "").replace("%d", ""):
                return 4096
            if n.tag == "Parameter":
                try:
                    plain = short_number(expr.parse(n.attributes.get("expression", "")))
                except expr.ExpressionError:
                    plain = False
                if not plain:
                    return 4096
                # An icon of a bitmap font is one glyph or word; numbers have up to six digits
                glyphs += 2 if f.tag == "BitmapFont" else 6
        wide = 1
        if f.tag == "BitmapFont":
            font = bitmap_fonts.get(f.attributes.get("family"))
            cells = [(number(c, "width"), number(c, "height")) for c in (font.all("Character", "Word") if font is not None else ())]
            if not cells or any(not w or not h for w, h in cells):
                return 4096
            wide = max(w / h for w, h in cells)
        spacing = number(f, "letterSpacing", "0")
        if spacing is None:
            return 4096
        total += (number(f, "size") or 0) * glyphs * (wide + max(0, spacing))
    return total


def lonely(nodes, strings, bitmap_fonts):
    """Ids of the pictures and bitmap fonts below which nothing but the ground has been drawn"""
    found = set()

    def place(node, regions):
        """Of what is in the coordinates of node, in those of its parent"""
        b = box(node)
        if b is None or moving(node, "x", "y", "width", "height", "pivotX", "pivotY", "scaleX", "scaleY") or (
                number(node, "scaleX", "1"), number(node, "scaleY", "1")) != (1, 1) or node.all("Gyro"):
            return [EVERYWHERE] if regions else []
        if moving(node, "angle") or number(node, "angle", "0") != 0:
            px, py = number(node, "pivotX", "0.5"), number(node, "pivotY", "0.5")
            if px is None or py is None:
                return [EVERYWHERE] if regions else []
            regions = [turned(r, b[2] * px, b[3] * py) for r in regions]
        return [moved(r, b[0], b[1]) for r in regions]

    def walk(node, before, masked=False):
        """Regions of node and all below it, in the coordinates of its parent; before: those drawn earlier, in the same"""
        if never_bright(node):
            return []
        # The alpha of a mask is what it is for
        masked = masked or node.attributes.get("renderMode", "SOURCE") != "SOURCE"
        b = box(node)
        own = ("box", 0, 0, b[2], b[3]) if b else EVERYWHERE
        if node.tag in ("PartImage", "PartText", "TimeText", "PartAnimatedImage", "HourHand", "MinuteHand", "SecondHand"):
            regions = [own]
            if node.tag in ("PartText", "TimeText"):
                regions = text_regions(node, strings, bitmap_fonts)
            elif node.tag.endswith("Hand"):
                px, py = number(node, "pivotX", "0.5"), number(node, "pivotY", "0.5")
                regions = [EVERYWHERE] if b is None or px is None or py is None else [turned(own, b[2] * px, b[3] * py)]
            regions = place(node, regions)
            # A bitmap font has icons rather than long words: it is looked for in its box
            if not masked and not any(meet(r, e) for r in (place(node, [own]) if b else [EVERYWHERE]) for e in before):
                found.update(id(n) for n in node.walk() if n.tag in ("Image", "BitmapFont"))
            return regions
        if node.tag == "PartDraw":
            return place(node, [r for c in node.children if c.tag in SHAPES + ("Arc", "Line") for r in shape_regions(c)])
        if node.tag in ("Group", "AnalogClock", "DigitalClock", "ComplicationSlot"):
            straight = place(node, [("box", 0, 0, 1, 1)])
            # Earlier ones in the coordinates of the children, if that is a shift only
            inside = [moved(e, -b[0], -b[1]) for e in before] if b and straight[:1] == [("box", b[0], b[1], b[0] + 1, b[1] + 1)] else (
                [EVERYWHERE] if before else [])
            return place(node, branches([node], inside, masked) if node.tag == "ComplicationSlot" else sequence(node.children, inside, masked))
        if node.tag in ("Condition", "ListConfiguration", "BooleanConfiguration"):
            return branches([node], before, masked)
        return []

    def branches(parents, before, masked):
        """One of them is drawn: they are not on top of each other"""
        out = []
        for p in parents:
            for c in p.children:
                if c.tag in ("Compare", "Default", "ListOption", "BooleanOption", "Complication"):
                    out += sequence(c.children, before, masked)
        return out

    def sequence(children, before, masked=False):
        out = []
        for c in children:
            out += walk(c, before + out, masked)
        return out

    sequence(nodes, [])
    return found


def without(picture, ground):
    """An icon of one colour on (parts of) the ground, with the ground made transparent. On that ground it looks as before.

    None if it is no such picture.
    """
    if max(picture.size) > LARGEST_ICON:
        return None
    pixels = list(picture.convert("RGBA").tobytes())
    pixels = [tuple(pixels[i:i + 4]) for i in range(0, len(pixels), 4)]
    solid = [p for p in pixels if p[3] > 250]
    if isinstance(ground, str) or sum(1 for p in solid if max(abs(p[i] - ground[i]) for i in range(3)) <= NEAR) < 0.01 * len(pixels):
        return None
    ink = max(solid, key=lambda p: sum((p[i] - ground[i]) ** 2 for i in range(3)))
    way = [ink[i] - ground[i] for i in range(3)]
    length = sum(w * w for w in way)
    if length < 60 ** 2:
        return None
    out, between = bytearray(), 0
    for p in pixels:
        t = min(1, max(0, sum((p[i] - ground[i]) * way[i] for i in range(3)) / length))
        if p[3] > 16 and max(abs(p[i] - ground[i] - t * way[i]) for i in range(3)) > 24:
            return None
        # Edges may be between the two, shades may not
        between += p[3] > 250 and 0.12 < t < 0.88
        out += bytes((*ink[:3], round(p[3] * t)))
    if between > MOST_BETWEEN * len(solid):
        return None
    return Image.frombytes("RGBA", picture.size, bytes(out))
