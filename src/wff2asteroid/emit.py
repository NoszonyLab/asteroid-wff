# SPDX-License-Identifier: GPL-3.0-or-later
"""A face as QML."""
import io
import json
import math
import re

from PIL import Image, ImageChops, ImageEnhance, UnidentifiedImageError

from . import ambient, coverage, expr, fonts, ground, sources
from .report import ConversionError, Report
from .tree import MOST, parse, to_float

DEFAULT_PATH = "/org/asteroidos/watchfaces"
# Of all converted faces together
SHARED_PATH = "/org/asteroidos/wff2asteroid"
DRAWN = ("Group", "PartText", "PartImage", "PartDraw", "PartAnimatedImage", "Condition", "ListConfiguration",
         "BooleanConfiguration", "AnalogClock", "DigitalClock", "ComplicationSlot")
EASING = {"LINEAR": "Linear", "EASE_IN": "InCubic", "EASE_OUT": "OutCubic", "EASE_IN_OUT": "InOutCubic",
          "OVERSHOOT": "OutBack"}
ALIGN = {"START": "Text.AlignLeft", "CENTER": "Text.AlignHCenter", "END": "Text.AlignRight"}
VERTICAL = {"TOP": "Text.AlignTop", "CENTER": "Text.AlignVCenter", "BOTTOM": "Text.AlignBottom",
            "CENTER_ON_BASELINE": "Text.AlignVCenter"}
WEIGHTS = {"THIN": 100, "ULTRA_LIGHT": 200, "EXTRA_LIGHT": 200, "LIGHT": 300, "NORMAL": 400, "MEDIUM": 500,
           "SEMI_BOLD": 600, "BOLD": 700, "ULTRA_BOLD": 800, "EXTRA_BOLD": 800, "BLACK": 900, "EXTRA_BLACK": 900}
WIDTHS = {"ULTRA_CONDENSED": 50, "EXTRA_CONDENSED": 62, "CONDENSED": 75, "SEMI_CONDENSED": 87, "NORMAL": 100,
          "SEMI_EXPANDED": 112, "EXPANDED": 125, "EXTRA_EXPANDED": 150, "ULTRA_EXPANDED": 200}
SYSTEM_PROVIDERS = {"STEP_COUNT": "steps", "WATCH_BATTERY": "battery", "HEART_RATE": "heart-rate",
                    "UNREAD_NOTIFICATION_COUNT": "notifications", "DATE": "date", "DAY_OF_WEEK": "weekday",
                    "DAY_AND_DATE": "date", "EMPTY": ""}
PROVIDER_HINTS = (("feelslike", "feels-like"), ("feels_like", "feels-like"), ("uvindex", "uv"), ("steps", "steps"), ("heartrate", "heart-rate"), ("heart_rate", "heart-rate"), ("battery", "battery"))
SOURCE_TYPES = {
    "battery": {"RANGED_VALUE", "SHORT_TEXT", "MONOCHROMATIC_IMAGE"},
    "steps": {"GOAL_PROGRESS", "RANGED_VALUE", "SHORT_TEXT", "MONOCHROMATIC_IMAGE"},
    "heart-rate": {"SHORT_TEXT", "MONOCHROMATIC_IMAGE"},
    "notifications": {"SHORT_TEXT", "MONOCHROMATIC_IMAGE"},
    "date": {"SHORT_TEXT", "LONG_TEXT", "MONOCHROMATIC_IMAGE"},
    "weekday": {"SHORT_TEXT", "LONG_TEXT"},
    "feels-like": {"SHORT_TEXT"}, "temperature": {"SHORT_TEXT"}, "uv": {"RANGED_VALUE", "SHORT_TEXT"},
    "high": {"SHORT_TEXT"}, "low": {"SHORT_TEXT"}, "weather": {"SHORT_TEXT", "LONG_TEXT"},
}
SOURCE_LABELS = {
    "": ("Empty", "Puste"), "battery": ("Battery", "Bateria"), "steps": ("Steps", "Kroki"),
    "heart-rate": ("Heart rate", "Tętno"), "notifications": ("Notifications", "Powiadomienia"),
    "date": ("Date", "Data"), "weekday": ("Day of the week", "Dzień tygodnia"),
    "feels-like": ("Feels like", "Odczuwalna"), "temperature": ("Temperature", "Temperatura"), "uv": ("UV index", "Indeks UV"),
    "high": ("Highest today", "Najwyższa dziś"), "low": ("Lowest today", "Najniższa dziś"), "weather": ("Weather", "Pogoda"),
}
# Attributes that decide how much is drawn
BOUNDED = {"x", "y", "width", "height", "scaleX", "scaleY", "centerX", "centerY", "radius", "thickness", "size", "cornerRadiusX",
           "cornerRadiusY", "startX", "startY", "endX", "endY", "dashPhase", "offsetX", "offsetY"}
MOST_DEPTH, MOST_REFERENCES, MOST_TEXT = 40, 500, 1000
NUMBER = re.compile(r"-?\d+(\.\d+)?$")


def num(value):
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


# In the JavaScript of a tint that is not there always
NO_TINT = '""'


def q(text):
    return json.dumps(text, ensure_ascii=False)


def paren(js):
    return js if re.fullmatch(r"[\w.]+|-?\d+(\.\d+)?", js) else f"({js})"


def block(head, *body):
    """Lines of QML: head, { body }"""
    out = [head + " {"]
    for part in body:
        for line in ([part] if isinstance(part, str) else part):
            out.append("    " + line if line else line)
    return out + ["}"]


class Scope:
    """What an expression can name at a place: the complication it is in."""

    def __init__(self, slot=None):
        self.slot = slot


class Emitter:
    def __init__(self, face, name, report=None, defaults=None, font_rights=False, background=None):
        self.face = face
        self.name = name
        self.report = report or Report()
        self.font_rights = font_rights
        self.background = background
        self.ground = None          # (r, g, b) of what the face is drawn on, if that is constant
        self.lonely = set()         # ids of pictures with nothing but the ground below them
        self.without_ground = {}
        self.defaults = dict(defaults or {})
        self.unused_defaults = set(self.defaults)
        self.files = {}             # path below <name>/: bytes
        self.images = {}            # (resource, tint): (file, width, height)
        self.fonts = {}             # resource: [id, set of characters or None for all]
        self.strings = set()
        self.clock = {}
        self.needs = set()
        self.configurations = {}
        self.slots = {}
        self.slot_options = {}
        self.bitmap_fonts = {}
        self.references = {}
        self.counter = 0
        self.identifiers = {}       # (kind, text): identifier
        self.reference_names = {}   # name: (property, sources it names), None while it is made
        self.reference_lines = []
        self.reference_depth = 0
        self.dark = 0               # inside of what cannot be seen in ambient mode
        self.options = []           # tests of the options it is in
        self.ambient_steps = set()
        self.hours = False
        self.ambient_slots = []
        self.step_goal = None

    # --- What is said about the face -----------------------------------------

    def line(self, node):
        return node.line if node is not None else 0

    def refuse(self, node, message):
        self.report.refused(self.line(node), message)

    def approximate(self, node, message):
        self.report.approximated(self.line(node), message)

    def unused(self, node, message):
        self.report.unused(self.line(node), message)

    def new_id(self, prefix):
        self.counter += 1
        return f"{prefix}{self.counter}"

    def ident(self, kind, text, *more):
        """An identifier for a name of the face: plain, and another one for every other name of its kind"""
        if (kind, text, more) not in self.identifiers:
            base = re.sub(r"[^A-Za-z0-9_]", "_", text)[:60] or "_"
            taken = {v.lower() for (k, *_), v in self.identifiers.items() if k == kind}
            name, n = base, 1
            while name.lower() in taken:
                n += 1
                name = f"{base}_{n}"
            self.identifiers[kind, text, more] = name
        return self.identifiers[kind, text, more]

    # --- Expressions -----------------------------------------------------------

    def parse(self, text, node):
        try:
            return expr.parse(text)
        except expr.ExpressionError as e:
            raise ConversionError(f"watchface.xml:{node.line}: {e}") from None

    def source(self, name, scope, node):
        base, n = sources.canonical(name)
        if base in sources.REFUSED:
            self.refuse(node, f"[{base}]: {sources.REFUSED[base]}")
            return "0"
        if base in sources.APPROXIMATED:
            self.approximate(node, f"[{base}]: {sources.APPROXIMATED[base]}")
        if base in sources.CLOCK:
            self.clock[base] = sources.CLOCK[base]
            return f"root.t_{base}"
        if base in ("STEP_COUNT", "STEP_PERCENT"):
            self.note_steps()
        if base.startswith("WEATHER.HOURS."):
            self.hours = True
        if base in sources.WATCH:
            if base in sources.NEEDS:
                self.needs.add(sources.NEEDS[base])
            return sources.WATCH[base].replace("data.", "watch.").replace("{n}", str(n))
        kind, _, rest = name.partition(".")
        if kind == "COMPLICATION" and scope.slot is not None:
            if rest in sources.COMPLICATION:
                return f"complication_{scope.slot}.{sources.COMPLICATION[rest]}"
        elif kind == "CONFIGURATION":
            option, _, index = rest.partition(".")
            found = self.configurations.get(option)
            if found and found["kind"] == "color":
                if index and not re.fullmatch("[0-9]{1,3}", index) or int(index or 0) >= found["count"]:
                    self.refuse(node, f"[{name}]: not every option has that colour")
                    return '"#ffffff"'
                return f"root.colors_{self.ident('cfg', option)}[{int(index or 0)}]"
            if found:
                return f"root.option_{self.ident('cfg', option)}"
        elif kind == "REFERENCE" and rest in self.references:
            return self.reference(rest, node)
        self.refuse(node, f"[{name}] is no source known here")
        return "0"

    def note_steps(self):
        self.uses_steps = True
        if not self.dark:
            self.ambient_steps.add(" && ".join(self.options) or "true")

    def reference(self, name, node):
        """One property for a Reference, however often it is named"""
        if name not in self.reference_names:
            self.reference_names[name] = None
            self.reference_depth += 1
            if self.reference_depth > MOST_DEPTH:
                raise ConversionError(f"watchface.xml:{node.line}: too many References that name References")
            parent, attribute, default, slot = self.references[name]
            # Who names it decides whether it is seen in ambient mode
            before, self.uses_steps, self.dark = getattr(self, "uses_steps", False), False, self.dark + 1
            js = self.attributes(parent, Scope(slot), {attribute: default})[attribute]
            found = f"reference_{self.ident('reference', name)}"
            self.reference_names[name] = (found, self.uses_steps)
            self.uses_steps, self.dark = before, self.dark - 1
            self.reference_depth -= 1
            self.reference_lines.append(f"readonly property var {found}: {js}")
        if self.reference_names[name] is None:
            raise ConversionError(f"watchface.xml:{node.line}: REFERENCE.{name} names itself")
        found, steps = self.reference_names[name]
        if steps:
            self.note_steps()
        return f"root.{found}"

    def js(self, text, scope, node):
        e = self.parse(text, node)
        for x in e.walk():
            if x.kind == "call" and x.value in ("icuText", "icuBestText") and len(x.args) == 1:
                pattern = x.args[0]
                slow = pattern.kind == "string" and not re.search("[sSA]", pattern.value)
                x.args.append(expr.Expr("raw", "root.minuteNow.getTime()" if slow else "root.now.getTime()"))
        for f in e.functions:
            if f == "rand":
                self.approximate(node, "rand(): a new value when something else in its expression changes")
            elif f in ("icuText", "icuBestText"):
                self.approximate(node, f"{f}(): the patterns of Qt, not all of ICU's")
        return expr.javascript(e, lambda name: self.source(name, scope, node))

    def ticks(self, text, node):
        """How often an expression can change: the fastest of the clock sources in it"""
        names = [sources.canonical(s)[0] for s in self.parse(text, node).sources]
        return {sources.CLOCK[n][0] for n in names if n in sources.CLOCK}

    def color(self, value, scope, node):
        value = value.strip()
        if value.startswith("["):
            return self.source(value[1:-1].strip(), scope, node)
        if not re.fullmatch(r"#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})", value):
            raise ConversionError(f"watchface.xml:{node.line}: no colour: {value}")
        return q(value)

    def colors(self, node, scope):
        value = node.need("colors").strip()
        if value.startswith("["):
            found = self.configurations.get(value[1:-1].partition(".")[2])
            if found and found["kind"] == "color":
                if len({len(c) for c in found["colors"].values()}) > 1:
                    self.refuse(node, f"{value}: its options have different numbers of colours")
                return [f"root.colors_{self.ident('cfg', found['id'])}[{i}]" for i in range(found["count"])]
            self.refuse(node, f"colours from {value}")
            return ['"#ffffff"', '"#ffffff"']
        return [self.color(v, scope, node) for v in value.split()]

    def attributes(self, node, scope, wanted, animations=None):
        """JavaScript of attributes of a node with its Transforms and Variants. wanted: {name: default}"""
        out = {}
        for name, default in wanted.items():
            value = node.get(name)
            if value is None:
                value = default
            if value is None:
                value = node.need(name)
            if "olor" in name:
                out[name] = self.color(value, scope, node) if value else ""
            elif value.strip().startswith("["):
                out[name] = self.js(value, scope, node)
            else:
                try:
                    if name.startswith("cornerRadius") and re.fullmatch("[0-9]{4,9}", value):
                        # A number to make it as round as can be
                        value = str(MOST)
                    out[name] = num(to_float(value))
                except ValueError:
                    raise ConversionError(f"watchface.xml:{node.line}: {node.tag} {name}: no number: {value}") from None
        for t in node.all("Transform"):
            target = t.need("target")
            if target not in out:
                continue
            t.visit()
            value = t.need("value")
            js = self.color(value, scope, t) if "olor" in target and value.startswith("#") else self.js(value, scope, t)
            mode = t.get("mode", "TO")
            out[target] = f"{paren(out[target] or NO_TINT)} + {paren(js)}" if mode == "BY" else js
            animation = t.first("Animation")
            if animation is not None:
                self.animation(animation.visit(), target, animations)
        for v in node.all("Variant"):
            target = v.need("target")
            if target not in out:
                continue
            v.visit()
            v.get("mode")
            value = v.need("value")
            js = self.color(value, scope, v) if "olor" in target and value.startswith("#") else self.js(value, scope, v)
            for a in ("duration", "startOffset", "interpolation", "controls", "angleDirection"):
                if v.get(a) is not None:
                    self.approximate(v, "the change to ambient mode happens at once")
            out[target] = f"root.ambient ? {paren(js)} : {paren(out[target] or NO_TINT)}"
        for name in BOUNDED & set(out):
            # What an expression gives is bounded on the watch, as what is written is here
            if not NUMBER.match(out[name]):
                out[name] = f"Wff.bound({out[name]})"
            elif abs(float(out[name])) > MOST:
                raise ConversionError(f"watchface.xml:{node.line}: {name} of {node.tag}: {out[name]}")
        return out

    def animation(self, node, target, animations):
        duration = node.number("duration")
        curve = node.get("interpolation", "LINEAR")
        easing = f"easing.type: Easing.{EASING.get(curve, 'Linear')}"
        controls = node.numbers("controls", (0.5, 0.5, 0.5, 0.5))
        if curve == "CUBIC_BEZIER":
            easing = f"easing.bezierCurve: [{', '.join(num(c) for c in controls)}, 1, 1]"
        if int(node.number("repeat", 0)) != 0:
            self.approximate(node, "an animation is not repeated")
        node.get("fps")
        direction = node.get("angleDirection", "NONE")
        if animations is None:
            self.approximate(node, f"no animation of {target} here")
            return
        kind = "ColorAnimation" if "olor" in target else "NumberAnimation"
        if target == "angle":
            kind = "RotationAnimation"
            easing += "; direction: RotationAnimation." + {"CLOCKWISE": "Clockwise", "COUNTER_CLOCKWISE": "Counterclockwise"}.get(
                direction, "Numerical")
        animations[target] = node, f"{kind} {{ duration: root.ambient ? 0 : {num(duration * 1000)}; {easing} }}"

    # --- The item a visual element is -------------------------------------------

    def unseen_in_ambient(self, node):
        """Whether the alpha is 0 there, as far as that is written down"""
        alpha = node.attributes.get("alpha", "255")
        for t in node.all("Transform"):
            if t.attributes.get("target") == "alpha":
                alpha = "?"
        for v in node.all("Variant"):
            if v.attributes.get("target") == "alpha":
                alpha = v.attributes.get("value", "").strip()
        return alpha == "0"

    def item(self, node, scope, body, layer=None, turn=None):
        dark = self.unseen_in_ambient(node)
        self.dark += dark
        try:
            return self.visible_item(node, scope, body, layer, turn)
        finally:
            self.dark -= dark

    def visible_item(self, node, scope, body, layer, turn):
        """The element with its place, its transforms and its alpha around body."""
        node.visit()
        animations = {}
        wanted = {"x": None, "y": None, "width": None, "height": None, "pivotX": "0.5", "pivotY": "0.5", "angle": "0",
                  "scaleX": "1", "scaleY": "1", "alpha": "255", "tintColor": ""}
        # Not every element has all of them
        has = coverage.NAMES["elements"][node.tag]
        a = {**wanted, **self.attributes(node, scope, {k: v for k, v in wanted.items() if k in has}, animations)}
        moving = {"x", "y", "width", "height", "alpha"} | ({"angle"} if a["angle"] != "0" else set())
        for target, (where, _) in animations.items():
            self.approximate(where, "an animation runs at the rate of the display" if target in moving
                             else f"no animation of {target}")
        animations = {t: js for t, (_, js) in animations.items()}
        node.get("name"), node.get("id")
        for gyro in node.all("Gyro"):
            gyro.dismiss()
            self.approximate(gyro, "Gyro: at rest, AsteroidOS faces do not follow the motion")
        for reader in node.all("ScreenReader"):
            reader.dismiss()
            self.unused(reader, "ScreenReader: AsteroidOS has none")
        for launch in node.all("Launch"):
            launch.dismiss()
            self.refuse(launch, f"Launch {launch.attributes.get('target', '')}: a tap on a face opens nothing")
        for localization in node.all("Localization"):
            localization.dismiss()
            self.refuse(localization, "Localization: no time zone or language other than the watch's")
        for reference in node.all("Reference"):
            reference.visit()
            reference.get("name"), reference.get("source"), reference.get("defaultValue")
        for t in node.all("Transform", "Variant"):
            if not t.visited:
                t.dismiss()
                self.refuse(t, f"{t.tag} of {t.attributes.get('target')} of {node.tag}")
        blend = node.get("blendMode", "SRC_OVER")
        if blend != "SRC_OVER":
            self.refuse(node, f"blendMode {blend}")
        lines = [f"x: {a['x']}", f"y: {a['y']}", f"width: {a['width']}", f"height: {a['height']}"]
        for target in ("x", "y", "width", "height"):
            if target in animations:
                lines.append(f"Behavior on {target} {{ {animations[target]} }}")
        transforms = []
        origin = (f"origin.x: {self.times(a['width'], a['pivotX'])}; origin.y: {self.times(a['height'], a['pivotY'])}")
        if (a["scaleX"], a["scaleY"]) != ("1", "1"):
            transforms.append(f"Scale {{ {origin}; xScale: {a['scaleX']}; yScale: {a['scaleY']} }}")
        if a["angle"] != "0":
            behavior = f"; Behavior on angle {{ {animations['angle']} }}" if "angle" in animations else ""
            transforms.append(f"Rotation {{ {origin}; angle: {a['angle']}{behavior} }}")
        if turn:
            transforms.append(f"Rotation {{ {origin}; angle: {turn} }}")
        if len(transforms) == 1:
            lines.append(f"transform: {transforms[0]}")
        elif transforms:
            lines.append(f"transform: [ {', '.join(transforms)} ]")
        if a["alpha"] != "255":
            lines.append(f"opacity: {self.alpha(a['alpha'])}")
            lines.append("visible: opacity > 0")
            if "alpha" in animations:
                lines.append(f"Behavior on opacity {{ {animations['alpha']} }}")
        if a["tintColor"] and layer != "own":
            self.approximate(node, "tintColor of what is not a picture: as if that were grey")
            lines += self.tint_lines(a["tintColor"])
        content = body(a)
        return block("Item", lines, content)

    @staticmethod
    def times(a, b):
        if NUMBER.match(a) and NUMBER.match(b):
            return num(float(a) * float(b))
        return f"{paren(a)} * {paren(b)}"

    @staticmethod
    def alpha(js):
        match = re.fullmatch(r"root\.ambient \? (\d+) : (\d+)", js)
        if match:
            return f"root.ambient ? {num(int(match[1]) / 255)} : {num(int(match[2]) / 255)}"
        return num(float(js) / 255) if NUMBER.match(js) else f"{paren(js)} / 255"

    def children(self, node, scope):
        return self.drawn([c for c in node.children if c.tag in DRAWN], scope)

    def drawn(self, nodes, scope):
        masks = [n for n in nodes if n.attributes.get("renderMode", "SOURCE") in ("MASK", "ALL")]
        out = []
        if not any(n.attributes.get("renderMode") == "MASK" for n in nodes):
            for n in nodes:
                n.get("renderMode")
                out += self.element(n, scope)
            return out
        content, mask = self.new_id("content"), self.new_id("mask")
        for target, chosen in ((content, [n for n in nodes if n.attributes.get("renderMode") != "MASK"]), (mask, masks)):
            inner = []
            for n in chosen:
                n.get("renderMode")
                inner += self.element(n, scope)
            out += block("Item", [f"id: {target}", "anchors.fill: parent", "visible: false", "layer.enabled: true"], inner)
        self.effects = True
        return out + block("MultiEffect", [f"source: {content}", "anchors.fill: parent", "maskEnabled: true",
                                           f"maskSource: {mask}"])

    def element(self, node, scope):
        handler = {
            "Group": self.group, "PartText": self.part_text, "PartImage": self.part_image, "PartDraw": self.part_draw,
            "Condition": self.condition, "ListConfiguration": self.list_configuration,
            "BooleanConfiguration": self.boolean_configuration, "AnalogClock": self.analog_clock,
            "DigitalClock": self.digital_clock, "ComplicationSlot": self.complication_slot,
        }.get(node.tag)
        if handler is None:
            node.dismiss()
            self.refuse(node, f"{node.tag}: {coverage.reason(node.tag)}")
            return []
        return handler(node, scope)

    def group(self, node, scope):
        return self.item(node, scope, lambda a: self.children(node, scope))

    # --- Choices ------------------------------------------------------------------

    def choice(self, branches, fast=False):
        """branches: [(JavaScript test or None, lines)], the first that holds is shown"""
        branches = [(test, lines) for test, lines in branches]
        if fast:
            out, before = [], []
            for test, lines in branches:
                conditions = [f"!{paren(b)}" for b in before] + ([paren(test)] if test else [])
                out += block("Item", ["anchors.fill: parent", f"visible: {' && '.join(conditions) or 'true'}"], lines)
                before.append(test or "true")
            return out
        components, select = [], "null"
        for test, lines in reversed(branches):
            name = self.new_id("branch")
            if lines:
                components = block("Component", [f"id: {name}"], block("Item", lines)) + components
            else:
                name = "null"
            select = f"{paren(test)} ? {name} : {select}" if test else name
        if not components:
            return []
        return block("Item", ["anchors.fill: parent"], components,
                     block("Loader", ["anchors.fill: parent", f"sourceComponent: {select}"]))

    def condition(self, node, scope):
        node.visit()
        tests, fast, branches = {}, False, []
        for e in node.all("Expressions"):
            for x in e.visit().all("Expression"):
                x.visit()
                name, text = x.need("name"), x.text
                tests[name] = paren(self.js(text, scope, x))
                fast = fast or bool(self.ticks(text, x) & {"second", "fast"})
        for c in node.all("Compare"):
            c.visit()
            test = c.need("expression")
            if test not in tests:
                raise ConversionError(f"watchface.xml:{c.line}: no Expression {test}")
            branches.append((tests[test], self.children(c, scope)))
        for d in node.all("Default"):
            branches.append((None, self.children(d.visit(), scope)))
        return self.choice(branches, fast)

    def list_configuration(self, node, scope):
        node.visit()
        name = node.need("id")
        if name not in self.configurations:
            raise ConversionError(f"watchface.xml:{node.line}: no configuration {name}")
        branches = []
        for option in node.all("ListOption"):
            option.visit()
            test = f"root.option_{self.ident('cfg', name)} === {q(option.need('id'))}"
            self.options.append(test)
            branches.append((test, self.children(option, scope)))
            self.options.pop()
        return self.choice(branches)

    def boolean_configuration(self, node, scope):
        node.visit()
        name = node.need("id")
        if name not in self.configurations:
            raise ConversionError(f"watchface.xml:{node.line}: no configuration {name}")
        branches = []
        for option in node.all("BooleanOption"):
            option.visit()
            test = f"root.option_{self.ident('cfg', name)} === {q(option.need('id').upper())}"
            self.options.append(test)
            branches.append((test, self.children(option, scope)))
            self.options.pop()
        return self.choice(branches)

    # --- Pictures -------------------------------------------------------------------

    def option_tints(self, js):
        """(property of the option, {option: colour}) of a colour of a configuration, None for another"""
        match = re.fullmatch(r"root\.colors_(\w+)\[(\d+)\]", js)
        for c in self.configurations.values():
            if match and self.ident("cfg", c["id"]) == match[1]:
                return f"root.option_{match[1]}", {o: v[int(match[2])] for o, v in c["colors"].items()}
        return None

    @staticmethod
    def tint_lines(tint):
        """A colour over an item, if it is there always or in ambient mode only"""
        if NO_TINT not in tint:
            return ["layer.enabled: true", f"layer.effect: Face.WffTint {{ tint: {tint} }}"]
        return [f'layer.enabled: {paren(tint)} !== ""', f'layer.effect: Face.WffTint {{ tint: {paren(tint)} || "white" }}']

    def tinted_source(self, resource, node, tint, filters=None):
        """JavaScript of the file of a picture with a colour that changes, and whether the colour is in it"""
        tints = self.option_tints(tint)
        if tints:
            files = ", ".join(f"{q(o)}: {q(self.name + '/' + self.image(resource, node, color, filters)[0])}" for o, color in tints[1].items())
            return f"({{ {files} }})[{tints[0]}]", True
        self.grey_only(resource, node)
        return q(self.name + "/" + self.image(resource, node, None, filters)[0]), False

    def grey_only(self, resource, node):
        found = self.face.images.get(resource.split("/")[-1])
        try:
            small = Image.open(io.BytesIO(found[1])).convert("RGBA").resize((32, 32)).tobytes() if found else b""
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            return
        if any(small[i + 3] > 32 and max(small[i:i + 3]) - min(small[i:i + 3]) > 24 for i in range(0, len(small), 4)):
            self.approximate(node, f"picture {resource}: a tint that changes colours it as if it were grey")

    def clear_image(self, resource, node, tint=None):
        """The file of a picture without the ground in it, if it has any and lies on nothing else"""
        if id(node) not in self.lonely or not self.ground or tint and self.ground != (0, 0, 0):
            return None
        return self.image(resource, node, tint, None, True)

    def image(self, resource, node, tint=None, filters=None, clear=False):
        """(file, width, height) of a resource, with a constant tint drawn into it"""
        name = resource.split("/")[-1]
        key = (name, tint, filters, clear)
        if key in self.images:
            return self.images[key]
        found = self.face.images.get(name)
        if not found:
            raise ConversionError(f"watchface.xml:{node.line}: no picture {name}")
        extension, data = found
        if extension not in (".png", ".webp", ".jpg", ".jpeg"):
            self.refuse(node, f"picture {name}{extension}: only PNG, WebP and JPEG")
            self.images[key] = ("", 1, 1)
            return self.images[key]
        try:
            picture = Image.open(io.BytesIO(data))
            if max(picture.size) > 4096:
                raise ConversionError(f"picture {name} is larger than 4096")
            picture.load()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
            raise ConversionError(f"picture {name}: {e}") from None
        if clear:
            picture = self.cleared(name, picture)
            if picture is None:
                self.images[key] = None
                return None
            self.approximate(node, f"picture {name}: over the wallpaper, what has the colour of the background in it is transparent")
        if tint or filters or clear:
            picture = picture.convert("RGBA")
            if filters:
                picture = self.filtered(picture, *filters)
            if tint:
                value = tint.strip("#")
                a = int(value[:2], 16) if len(value) == 8 else 255
                r, g, b = (int(value[-6:][i:i + 2], 16) for i in (0, 2, 4))
                picture = ImageChops.multiply(picture, Image.new("RGBA", picture.size, (r, g, b, a)))
            out = io.BytesIO()
            picture.save(out, "PNG", optimize=True)
            extension, data = ".png", out.getvalue()
        same = next((f for f, content in self.files.items() if content == data and f.startswith("img/")), None)
        # Two pictures never share a file, whatever their names
        file = same or f"img/{self.ident('image', name, tint, filters, clear).lower()}{extension}"
        self.files[file] = data
        self.images[key] = (file, *picture.size)
        return self.images[key]

    def cleared(self, name, picture):
        if (name, self.ground) not in self.without_ground:
            self.without_ground[name, self.ground] = ground.without(picture, self.ground)
        return self.without_ground[name, self.ground]

    @staticmethod
    def filtered(picture, hue, saturate, brightness):
        alpha = picture.getchannel("A")
        rgb = picture.convert("RGB")
        if hue:
            h, s, v = rgb.convert("HSV").split()
            h = h.point(lambda x: int(x + hue * 256 / 360) % 256)
            rgb = Image.merge("HSV", (h, s, v)).convert("RGB")
        rgb = ImageEnhance.Brightness(ImageEnhance.Color(rgb).enhance(saturate)).enhance(brightness)
        rgb.putalpha(alpha)
        return rgb

    def part_image(self, node, scope):
        filters = None
        for f in node.all("ImageFilters"):
            for hsb in f.visit().all("HsbFilter"):
                hsb.visit()
                filters = (hsb.number("hueRotate", 0), hsb.number("saturate", 1), hsb.number("brightness", 1))
                self.approximate(hsb, "HsbFilter: hue, saturation and brightness as Pillow has them")
                for t in hsb.all("Transform"):
                    t.dismiss()
                    self.refuse(t, "a filter that changes")
        image = node.first("Image")
        if image is None:
            for c in node.all("Images", "Photos"):
                c.dismiss()
                self.refuse(c, f"{c.tag}: {coverage.reason(c.tag)}")
            return self.item(node, scope, lambda a: [])

        def body(a):
            image.visit()
            resource, tint = image.need("resource"), a["tintColor"]
            if resource.startswith("["):
                source = self.source(resource[1:-1], scope, image)
                shown = f'{paren(tint)} || "white"' if NO_TINT in tint else tint
                return block("Face.WffIcon", ["anchors.fill: parent", f"name: {source}"] + ([f"color: {shown}"] if tint else []))
            constant = bool(re.fullmatch(r'"#[0-9A-Fa-f]+"', tint))
            file, w, h = self.image(resource, image, json.loads(tint) if constant else None, filters)
            shown = q(self.name + "/" + file)
            done = False
            if tint and not constant:
                shown, done = self.tinted_source(resource, image, tint, filters)
            clear = None if filters or tint and not constant else self.clear_image(resource, image, json.loads(tint) if constant else None)
            if clear:
                shown = f"root.overWallpaper ? {q(self.name + '/' + clear[0])} : {shown}"
            lines = ["anchors.fill: parent", f"source: {shown}"]
            if NUMBER.match(a["width"]) and float(a["width"]) < w:
                lines += [f"sourceSize: Qt.size({a['width']}, {a['height']})"]
            lines.append("smooth: true")
            if tint and not constant and not done:
                lines += self.tint_lines(tint)
            return block("Image", lines)
        return self.item(node, scope, body, layer="own")

    # --- Drawing ----------------------------------------------------------------------

    def part_draw(self, node, scope):
        def body(a):
            out = []
            for shape in node.children:
                if shape.tag in ("Rectangle", "RoundRectangle", "Ellipse", "Line", "Arc"):
                    out += self.shape(shape.visit(), scope)
            return out
        return self.item(node, scope, body)

    def shape(self, node, scope):
        for reference in node.all("Reference"):
            reference.visit()
            reference.get("name"), reference.get("source"), reference.get("defaultValue")
        fill, stroke, weighted = node.first("Fill"), node.first("Stroke"), node.first("WeightedStroke")
        names = {"Rectangle": ("x", "y", "width", "height"), "Ellipse": ("x", "y", "width", "height"),
                 "RoundRectangle": ("x", "y", "width", "height", "cornerRadiusX", "cornerRadiusY"),
                 "Line": ("startX", "startY", "endX", "endY"),
                 "Arc": ("centerX", "centerY", "width", "height", "startAngle", "endAngle")}[node.tag]
        direction = node.get("direction", "CLOCKWISE") if node.tag == "Arc" else "CLOCKWISE"
        g = self.attributes(node, scope, dict.fromkeys(names))
        out = []
        f = self.paint(fill, scope) if fill is not None else None
        s = self.paint(stroke, scope) if stroke is not None else None
        if f and node.tag in ("Arc", "Line"):
            self.refuse(fill, f"Fill of {node.tag}")
        if f:
            out += self.filled(node, g, f)
        if weighted is not None:
            out += self.weighted(node, weighted, g, scope, direction)
        if s:
            out += self.stroked(node, g, s, direction)
        for t in node.all("Transform", "Variant"):
            if not t.visited:
                t.dismiss()
                self.refuse(t, f"{t.tag} of {t.attributes.get('target')} of {node.tag}")
        return out

    def paint(self, node, scope):
        node.visit()
        wanted = {"color": None}
        if node.tag == "Stroke":
            wanted["thickness"] = None
            wanted["dashPhase"] = "0"
        a = self.attributes(node, scope, wanted)
        paint = {"node": node, **a, "gradient": None}
        if node.tag == "Stroke":
            paint["cap"] = node.get("cap", "BUTT")
            paint["join"] = node.get("join", "MITER")
            paint["dash"] = node.numbers("dashIntervals")
            if paint["dash"] and (min(paint["dash"]) < 0 or sum(paint["dash"]) < 0.5):
                raise ConversionError(f"watchface.xml:{node.line}: dashIntervals {node.get('dashIntervals')}")
        for reference in node.all("Reference"):
            reference.visit()
            reference.get("name"), reference.get("source"), reference.get("defaultValue")
        gradients = node.all("LinearGradient", "RadialGradient", "SweepGradient")
        for gradient in gradients[:-1]:
            gradient.dismiss()
        if gradients:
            gradient = gradients[-1].visit()
            names = {"LinearGradient": ("startX", "startY", "endX", "endY"),
                     "RadialGradient": ("centerX", "centerY", "radius"),
                     "SweepGradient": ("centerX", "centerY", "startAngle", "endAngle")}[gradient.tag]
            colors = self.colors(gradient, scope)
            positions = [num(p) for p in gradient.numbers("positions")]
            if len(positions) != len(colors):
                positions = [num(i / max(1, len(colors) - 1)) for i in range(len(colors))]
            geometry = self.attributes(gradient, scope, dict.fromkeys(names))
            if node.tag == "Fill" and gradient.tag == "SweepGradient" and not all(
                    NUMBER.match(geometry[k]) for k in ("startAngle", "endAngle")):
                self.refuse(gradient, "a SweepGradient of a Fill with angles that change")
            if gradient.get("direction", "CLOCKWISE") == "COUNTER_CLOCKWISE":
                self.refuse(gradient, "a counter-clockwise SweepGradient")
            paint["gradient"] = (gradient.tag, geometry, colors, positions)
        for t in node.all("Transform", "Variant"):
            if not t.visited:
                t.dismiss()
                self.refuse(t, f"{t.tag} of {t.attributes.get('target')} of {node.tag}")
        return paint

    @staticmethod
    def same(a, b):
        return a == b or bool(NUMBER.match(a) and NUMBER.match(b) and float(a) == float(b))

    def filled(self, node, g, paint):
        tag = node.tag
        if tag in ("Arc", "Line"):
            return []
        circle = tag == "Ellipse" and self.same(g["width"], g["height"])
        plain = tag == "Rectangle" or circle or (tag == "RoundRectangle" and self.same(g["cornerRadiusX"], g["cornerRadiusY"]))
        if paint["gradient"] is None and plain:
            lines = [f"x: {g['x']}", f"y: {g['y']}", f"width: {g['width']}", f"height: {g['height']}", f"color: {paint['color']}"]
            if circle:
                lines.append("radius: width / 2")
            elif tag == "RoundRectangle":
                lines.append(f"radius: {g['cornerRadiusX']}")
            if tag != "Rectangle":
                lines.append("antialiasing: true")
            return block("Rectangle", lines)
        return self.path(node, g, fill=paint)

    def stroked(self, node, g, paint, direction):
        tag = node.tag
        gradient = paint["gradient"]
        sweep = gradient is None or gradient[0] == "SweepGradient"
        round_shape = tag in ("Arc", "Ellipse") and self.same(g["width"], g["height"])
        if round_shape and sweep and len(paint["dash"]) in (0, 2) and (gradient is None or len(gradient[2]) >= 2):
            if tag == "Ellipse":
                r = self.times(g["width"], "0.5")
                g = {"centerX": f"{g['x']} + {r}", "centerY": f"{g['y']} + {r}", "width": g["width"], "startAngle": "0",
                     "endAngle": "360"}
                g["centerX"], g["centerY"] = self.fold(g["centerX"]), self.fold(g["centerY"])
            return self.arc(node, g, paint, direction)
        if gradient is not None:
            self.refuse(paint["node"], f"a {gradient[0]} along a stroke of this {tag}")
            return []
        return self.path(node, g, stroke=paint, direction=direction)

    @staticmethod
    def fold(js):
        match = re.fullmatch(r"(-?[\d.]+) \+ (-?[\d.]+)", js)
        return num(float(match[1]) + float(match[2])) if match else js

    def arc(self, node, g, paint, direction="CLOCKWISE"):
        start, end = g["startAngle"], g["endAngle"]
        if direction == "COUNTER_CLOCKWISE":
            start, end = end, self.beyond(start, end)
        radius = self.times(g["width"], "0.5")
        lines = []
        known = all(NUMBER.match(v) for v in (g["centerX"], g["centerY"], radius, paint["thickness"]))
        if known:
            # The item covers the arc only, not the circle, where that is known
            cx, cy, r, w = (float(v) for v in (g["centerX"], g["centerY"], radius, paint["thickness"]))
            angles = [float(start), float(end)] if NUMBER.match(start) and NUMBER.match(end) else [0, 360]
            x0, y0, x1, y1 = arc_box(cx, cy, r, w / 2 + 2, *angles)
            lines += [f"x: {num(x0)}", f"y: {num(y0)}", f"width: {num(x1 - x0)}", f"height: {num(y1 - y0)}",
                      f"centerX: {num(cx - x0)}", f"centerY: {num(cy - y0)}"]
        else:
            lines += ["anchors.fill: parent", f"centerX: {g['centerX']}", f"centerY: {g['centerY']}"]
        lines += [f"radius: {radius}", f"thickness: {paint['thickness']}", f"startAngle: {start}", f"endAngle: {end}",
                  f"color: {paint['color']}"]
        cap = {"BUTT": 0, "ROUND": 1, "SQUARE": 2}.get(paint["cap"], 0)
        if cap:
            lines.append(f"cap: {cap}")
        if paint["dash"]:
            on, off = paint["dash"]
            lines += [f"dashOn: {num(on)}", f"dashOff: {num(off)}"]
            if paint["dashPhase"] != "0":
                lines.append(f"dashPhase: {paint['dashPhase']}")
        if paint["gradient"]:
            _, where, colors, positions = paint["gradient"]
            if not (self.same(where["centerX"], g["centerX"]) and self.same(where["centerY"], g["centerY"])):
                self.approximate(paint["node"], "a SweepGradient around another centre than its arc's is drawn around the arc's")
            lines += block("gradient: ConicalGradient", self.conical(where, colors, positions, (
                [num(cx - x0), num(cy - y0)] if known else [g["centerX"], g["centerY"]])))
        return block("Face.WffArc", lines)

    @staticmethod
    def beyond(start, end):
        """The start of a counter-clockwise arc as an angle after its end"""
        if NUMBER.match(start) and NUMBER.match(end):
            return num(float(start) + (360 if float(start) < float(end) else 0))
        return f"{paren(start)} < {paren(end)} ? {paren(start)} + 360 : {paren(start)}"

    def weighted(self, node, weighted, g, scope, direction):
        weighted.visit()
        a = self.attributes(weighted, scope, {"thickness": None})
        cap, gap = weighted.get("cap", "BUTT"), weighted.number("discreteGap", 0)
        weighted.get("join")
        for t in weighted.all("Transform", "Reference"):
            t.dismiss()
            self.refuse(t, "a WeightedStroke that changes")
        raw = weighted.need("weights") if "weights" in weighted.attributes else ""
        if "[" in raw or "[" in weighted.need("colors") or weighted.flag("interpolate") or node.tag != "Arc" \
                or not all(NUMBER.match(v) for v in g.values()) or direction != "CLOCKWISE" or not self.same(g["width"], g["height"]):
            self.refuse(weighted, "WeightedStroke other than of constant weights and colours along a clockwise arc of a circle")
            return []
        colors, weights = self.colors(weighted, scope), weighted.numbers("weights") or [1.0]
        if sum(weights) <= 0 or min(weights) < 0:
            raise ConversionError(f"watchface.xml:{weighted.line}: weights {raw}")
        start, end, radius = float(g["startAngle"]), float(g["endAngle"]), float(g["width"]) / 2
        space = math.degrees(gap / radius) if radius else 0
        room = (end - start) - space * (len(weights) - 1)
        out, at = [], start
        for i, weight in enumerate(weights):
            length = room * weight / sum(weights)
            part = {**g, "startAngle": num(at), "endAngle": num(at + length)}
            out += self.arc(node, part, {"color": colors[min(i, len(colors) - 1)], "thickness": a["thickness"], "cap": cap,
                                         "dash": [], "gradient": None, "node": weighted})
            at += length + space
        return out

    def path(self, node, g, fill=None, stroke=None, direction="CLOCKWISE"):
        """Anything else is a Shape."""
        tag = node.tag
        lines = [f"fillColor: {fill['color'] if fill else q('transparent')}"]
        if stroke:
            lines += [f"strokeColor: {stroke['color']}", f"strokeWidth: {stroke['thickness']}",
                      "capStyle: ShapePath." + {"ROUND": "RoundCap", "SQUARE": "SquareCap"}.get(stroke["cap"], "FlatCap"),
                      "joinStyle: ShapePath." + {"ROUND": "RoundJoin", "BEVEL": "BevelJoin"}.get(stroke["join"], "MiterJoin")]
            if stroke["dash"]:
                unit = f" / {paren(stroke['thickness'])}"
                lines += ["strokeStyle: ShapePath.DashLine",
                          f"dashPattern: [{', '.join(num(d) + unit for d in stroke['dash'])}]",
                          f"dashOffset: {paren(stroke['dashPhase'])}{unit}"]
        else:
            lines.append("strokeWidth: -1")
        if fill and fill["gradient"]:
            lines.append("fillGradient: " + self.gradient(fill["gradient"]))
        if tag == "Line":
            lines += [f"startX: {g['startX']}", f"startY: {g['startY']}", f"PathLine {{ x: {g['endX']}; y: {g['endY']} }}"]
        elif tag == "Arc":
            start, end = g["startAngle"], g["endAngle"]
            if direction == "COUNTER_CLOCKWISE":
                start, end = end, self.beyond(start, end)
            sweep = f"{paren(end)} - {paren(start)}"
            lines.append(f"PathAngleArc {{ centerX: {g['centerX']}; centerY: {g['centerY']}; radiusX: {self.times(g['width'], '0.5')}; "
                         f"radiusY: {self.times(g['height'], '0.5')}; startAngle: {paren(start)} - 90; sweepAngle: {sweep} }}")
        elif tag == "Ellipse":
            rx, ry = self.times(g["width"], "0.5"), self.times(g["height"], "0.5")
            lines.append(f"PathAngleArc {{ centerX: {paren(g['x'])} + {paren(rx)}; centerY: {paren(g['y'])} + {paren(ry)}; radiusX: {rx}; "
                         f"radiusY: {ry}; startAngle: 0; sweepAngle: 360 }}")
        else:
            radius = ""
            if tag == "RoundRectangle":
                radius = f"; radius: {g['cornerRadiusX']}"
                if not self.same(g["cornerRadiusX"], g["cornerRadiusY"]):
                    self.approximate(node, "corners are round, with cornerRadiusX")
            lines.append(f"PathRectangle {{ x: {g['x']}; y: {g['y']}; width: {g['width']}; height: {g['height']}{radius} }}")
        return block("Shape", ["anchors.fill: parent", "preferredRendererType: Shape.CurveRenderer"], block("ShapePath", lines))

    def conical(self, where, colors, positions, center):
        """Lines of a ConicalGradient. Qt counts counter-clockwise from the right and takes a whole turn: what is not the
        gradient has its last colour."""
        start, end = where["startAngle"], where["endAngle"]
        constant = NUMBER.match(start) and NUMBER.match(end)
        part = min(1, max(0.001, (float(end) - float(start)) / 360)) if constant else f"Math.max(0.001, {paren(end)} - {paren(start)}) / 360"

        def at(i):
            # Two stops at one place would be one: a little apart, in their order
            apart = i * 0.0002
            if constant:
                return num(min(1, max(0, 1 - part * float(positions[i]) - apart)))
            return f"Math.max(0, Math.min(1, 1 - {part} * {positions[i]} - {num(apart)}))"
        lines = [f"centerX: {center[0]}", f"centerY: {center[1]}", f"angle: {num(90 - float(start)) if constant else f'90 - {paren(start)}'}",
                 f"GradientStop {{ position: 0; color: {colors[-1]} }}"]
        for i in reversed(range(len(colors))):
            lines.append(f"GradientStop {{ position: {at(i)}; color: {colors[i]} }}")
        return lines

    def gradient(self, gradient):
        tag, g, colors, positions = gradient
        if tag == "LinearGradient":
            head = f"LinearGradient {{ x1: {g['startX']}; y1: {g['startY']}; x2: {g['endX']}; y2: {g['endY']}"
        elif tag == "RadialGradient":
            head = (f"RadialGradient {{ centerX: {g['centerX']}; centerY: {g['centerY']}; centerRadius: {g['radius']}; "
                    f"focalX: centerX; focalY: centerY")
        else:
            return f"ConicalGradient {{ {'; '.join(self.conical(g, colors, positions, (g['centerX'], g['centerY']))[:3])}; " + " ".join(
                self.conical(g, colors, positions, (g["centerX"], g["centerY"]))[3:]) + " }"
        stops = " ".join(f"GradientStop {{ position: {p}; color: {c} }}" for p, c in zip(positions, colors))
        return f"{head}; {stops} }}"

    # --- Text -----------------------------------------------------------------------------

    def font_id(self, family, characters, node):
        """Expression of the font family, or None for a font of the system"""
        name = family.split("/")[-1]
        if name in self.face.fonts:
            if name not in self.fonts:
                if not self.font_rights and not fonts.is_free(self.face.fonts[name]):
                    self.refuse(node, f"font {name}: nothing in it says that it may be passed on (--font-rights)")
                self.fonts[name] = [f"font_{self.ident('font', name)}", set()]
            entry = self.fonts[name]
            entry[1] = None if characters is None or entry[1] is None else entry[1] | set(characters)
            return f"{entry[0]}.font.family"
        self.approximate(node, f"font {family}: not in the face, Noto Sans of the watch")
        return '"Noto Sans"'

    def pieces(self, node, scope, style):
        """[(JavaScript of text or an InlineImage node, style, characters or None)] of mixed content"""
        out = []
        for c in node.content:
            if isinstance(c, str):
                text = c
                if "\n" in text:
                    text = text.strip()
                if text:
                    text, js = self.literal(text)
                    out.append((self.cased(js, style), style, set(text.upper() + text.lower())))
                continue
            if c.tag == "Template":
                js, characters = self.template(c.visit(), scope)
                out.append((self.cased(js, style), style, characters))
            elif c.tag in ("Upper", "Lower"):
                out += self.pieces(c.visit(), scope, {**style, "case": c.tag})
            elif c.tag in ("Underline", "StrikeThrough"):
                out += self.pieces(c.visit(), scope, {**style, c.tag: True})
            elif c.tag in ("Shadow", "OutGlow", "Outline"):
                c.visit()
                wanted = {"color": None}
                wanted.update({"Shadow": {"offsetX": "0", "offsetY": "0", "radius": "0"}, "OutGlow": {"radius": "0"},
                               "Outline": {"width": "1"}}[c.tag])
                a = self.attributes(c, scope, wanted)
                self.approximate(c, {"Shadow": "Shadow: a blur of another kind", "OutGlow": "OutGlow: a blur of another kind",
                                     "Outline": "Outline: one pixel wide"}[c.tag])
                for r in c.all("Reference"):
                    r.visit()
                    r.get("name"), r.get("source"), r.get("defaultValue")
                out += self.pieces(c, scope, {**style, c.tag: a})
            elif c.tag == "InlineImage":
                out.append((c.visit(), style, set()))
            elif c.tag in ("Transform", "Variant", "Reference"):
                continue
            else:
                c.dismiss()
                self.refuse(c, f"{c.tag} in text")
        return out

    def literal(self, text):
        if len(text) > MOST_TEXT:
            raise ConversionError(f"a text of more than {MOST_TEXT} characters")
        name = text[8:] if text.startswith("@string/") else text
        if name in self.face.strings:
            if any(len(t) > MOST_TEXT for t in self.face.strings[name].values()):
                raise ConversionError(f"string {name} of more than {MOST_TEXT} characters")
            self.strings.add(name)
            return "".join(self.face.strings[name].values()), f"root.tr({q(name)})"
        return text, q(text)

    @staticmethod
    def cased(js, style):
        if style.get("case") == "Upper":
            return f"{paren(js)}.toLocaleUpperCase()"
        if style.get("case") == "Lower":
            return f"{paren(js)}.toLocaleLowerCase()"
        return js

    def template(self, node, scope):
        pattern = "".join(c if "\n" not in c else c.strip() for c in node.content if isinstance(c, str))
        pattern, pattern_js = self.literal(pattern)
        for width in re.findall(r"%(?:\d+\$)?[-+0 ,]*(\d*)(?:\.(\d+))?[a-zA-Z]", pattern):
            if any(int(w or 0) > 100 for w in width):
                self.refuse(node, f"Template {pattern[:40]}: a width of more than 100")
        args, characters = [], set(pattern)
        for p in node.all("Parameter"):
            p.visit()
            text = p.need("expression")
            args.append(self.js(text, scope, p))
            characters = None if characters is None or self.wordy(text, p) or "x" in pattern.lower() else characters | set("0123456789-+.,: ")
        if pattern_js == '"%s"' and len(args) == 1:
            return f"String({args[0]})", characters
        return f"Wff.format({', '.join([pattern_js] + args)})", characters

    def wordy(self, text, node):
        e = self.parse(text, node)
        for s in e.sources:
            base = sources.canonical(s)[0]
            kind = sources.CLOCK.get(base, ("", "", ""))[1]
            if kind == "string" and not base.endswith("_Z"):
                return True
            if kind == "" and base not in sources.WATCH or base.endswith("_NAME"):
                return True
        return any(f in ("icuText", "icuBestText", "numberFormat") for f in e.functions) or \
            any(x.kind == "string" for x in e.walk())

    def font_lines(self, node, scope, characters, style):
        a = self.attributes(node, scope, {"size": None, "color": "#FFFFFF"})
        family = node.need("family")
        size = a["size"]
        if NUMBER.match(size) and float(size) != int(float(size)):
            self.approximate(node, f"font size {size}: whole pixels")
            size = str(max(1, round(float(size))))
        elif not NUMBER.match(size):
            size = f"Math.max(1, Math.round({size}))"
        known = family.split("/")[-1] in self.face.fonts
        lines = [f"font.family: {self.font_id(family, characters, node)}", f"font.pixelSize: {size}", f"color: {a['color']}"]
        weight, width, slant = node.get("weight"), node.get("width"), node.get("slant")
        if weight and not known:
            lines.append(f"font.weight: {WEIGHTS.get(weight, 400)}")
        if width and not known and width != "NORMAL":
            lines.append(f"font.stretch: {WIDTHS.get(width, 100)}")
        if width and known and width != "NORMAL":
            self.approximate(node, "width of a font that the face brings along: the one of its file")
        if slant == "ITALIC":
            lines.append("font.italic: true")
        if known and (weight or "NORMAL") != "NORMAL":
            self.approximate(node, "weight of a font that the face brings along: the one of its file")
        spacing = node.number("letterSpacing", 0)
        if spacing:
            lines.append(f"font.letterSpacing: {self.times(num(spacing), size)}")
        if style.get("Underline"):
            lines.append("font.underline: true")
        if style.get("StrikeThrough"):
            lines.append("font.strikeout: true")
        if style.get("Outline"):
            lines += ["style: Text.Outline", f"styleColor: {style['Outline']['color']}"]
        effects = [e for e in ("Shadow", "OutGlow") if style.get(e)]
        if len(effects) > 1:
            self.approximate(node, "a shadow and a glow on the same text: only the shadow")
        for effect in effects[:1]:
            if style.get(effect):
                e = style[effect]
                self.effects = True
                offset = f"; shadowHorizontalOffset: {e.get('offsetX', '0')}; shadowVerticalOffset: {e.get('offsetY', '0')}"
                lines += ["layer.enabled: true", f"layer.effect: MultiEffect {{ shadowEnabled: true; shadowColor: {e['color']}; "
                          f"blurMax: 32; shadowBlur: Math.min(1, {paren(e['radius'])} / 32){offset} }}"]
        return lines

    def part_text(self, node, scope):
        text = node.first("Text", "TextCircular")
        if text is None:
            raise ConversionError(f"watchface.xml:{node.line}: PartText without text")
        text.visit()
        if text.tag == "TextCircular":
            return self.item(node, scope, lambda a: self.circular(text, scope))
        return self.item(node, scope, lambda a: self.plain_text(text, scope))

    def alignment(self, node, lines_default="CENTER"):
        # A wrong value has been refused before
        align = ALIGN.get(node.get("align", "CENTER"), "Text.AlignHCenter")
        vertical = node.get("verticalAlign", lines_default)
        if vertical == "CENTER_ON_BASELINE":
            self.approximate(node, "CENTER_ON_BASELINE: in the middle of the line")
        return align, VERTICAL.get(vertical, "Text.AlignVCenter")

    def plain_text(self, text, scope):
        lines_at_most = int(text.number("maxLines", 1))
        align, vertical = self.alignment(text, "CENTER" if lines_at_most == 1 else "TOP")
        ellipsis, auto = text.flag("ellipsis"), text.flag("isAutoSize")
        spacing = text.number("lineSpacing", 0)
        bitmap = text.first("BitmapFont")
        if bitmap is not None:
            if len(text.all("Font", "BitmapFont")) > 1:
                self.refuse(text, "a BitmapFont next to another font in one Text")
            if ellipsis or auto or lines_at_most != 1 or spacing:
                self.approximate(text, "text of a BitmapFont is on one line, neither shortened nor made smaller")
            return self.bitmap_text(bitmap.visit(), scope, align, vertical, None)
        pieces = []
        least = 12
        for font in text.all("Font"):
            font.visit()
            least = int(font.number("minSize", 12))
            for r in font.all("Reference"):
                r.visit()
                r.get("name"), r.get("source"), r.get("defaultValue")
            for js, style, characters in self.pieces(font, scope, {}):
                pieces.append((font, js, style, characters))
        one_style = len({(id(f), tuple(sorted(map(str, s.items())))) for f, j, s, c in pieces}) <= 1
        if pieces and one_style and all(isinstance(j, str) for _, j, _, _ in pieces):
            font, _, style, _ = pieces[0]
            characters = set()
            for _, _, _, c in pieces:
                characters = None if c is None or characters is None else characters | c
            js = " + ".join(paren(j) for _, j, _, _ in pieces) if len(pieces) > 1 else pieces[0][1]
            lines = ["anchors.fill: parent", f"text: {js}", "textFormat: Text.PlainText", f"horizontalAlignment: {align}",
                     f"verticalAlignment: {vertical}"]
            lines += self.font_lines(font, scope, characters, style)
            if lines_at_most != 1:
                lines.append("wrapMode: Text.Wrap")
                if lines_at_most > 0:
                    lines.append(f"maximumLineCount: {lines_at_most}")
                if spacing:
                    self.approximate(text, "lineSpacing: as a factor of the line")
                    lines.append(f"lineHeight: 1 + {num(spacing)} / font.pixelSize")
            if ellipsis:
                lines.append("elide: Text.ElideRight")
            if auto:
                lines += ["fontSizeMode: Text.Fit", f"minimumPixelSize: {least}"]
            return block("Text", lines)
        if lines_at_most != 1:
            self.approximate(text, "text of several fonts is on one line")
        if ellipsis or auto:
            self.approximate(text, "text of several fonts is neither shortened nor made smaller")
        row = []
        for font, js, style, characters in pieces:
            if not isinstance(js, str):
                row += self.inline_image(js, scope)
                continue
            row += block("Text", [f"text: {js}", "textFormat: Text.PlainText", "y: parent.ascent - baselineOffset"],
                         self.font_lines(font, scope, characters, style))
        return block("Face.WffTextRow", ["anchors.fill: parent", f"align: {align}", f"verticalAlign: {vertical}"], row)

    def inline_image(self, node, scope):
        resource = node.need("resource")
        a = self.attributes(node, scope, {"width": None, "height": None, "color": "#FFFFFFFF", "overlapLeft": "0",
                                          "overlapRight": "0"})
        if node.get("source"):
            self.refuse(node, "InlineImage with a source")
        for r in node.all("Reference"):
            r.dismiss()
        if a["overlapLeft"] != "0" or a["overlapRight"] != "0":
            self.approximate(node, "InlineImage: no overlap")
        constant = re.fullmatch(r'"#[0-9A-Fa-f]+"', a["color"])
        tint = json.loads(a["color"]) if constant and a["color"].upper() not in ('"#FFFFFFFF"', '"#FFFFFF"') else None
        file, _, _ = self.image(resource, node, tint)
        lines = [f"source: {q(self.name + '/' + file)}", f"width: {a['width']}", f"height: {a['height']}",
                 "y: parent.ascent - height"]
        if not constant:
            lines += ["layer.enabled: true", f"layer.effect: Face.WffTint {{ tint: {a['color']} }}"]
        return block("Image", lines)

    def circular(self, text, scope):
        align, vertical = self.alignment(text)
        if vertical != "Text.AlignVCenter":
            self.approximate(text, "TextCircular: in the middle of its line")
        g = self.attributes(text, scope, dict.fromkeys(("centerX", "centerY", "width", "height", "startAngle", "endAngle")))
        for r in text.all("Reference"):
            r.visit()
            r.get("name"), r.get("source"), r.get("defaultValue")
        if not self.same(g["width"], g["height"]):
            self.approximate(text, "TextCircular on a circle, not on an ellipse")
        if text.flag("ellipsis") or text.flag("isAutoSize"):
            self.approximate(text, "TextCircular is neither shortened nor made smaller")
        fonts_here = text.all("Font", "BitmapFont")
        if len(fonts_here) != 1 or fonts_here[0].tag == "BitmapFont":
            for f in fonts_here:
                f.dismiss()
            self.refuse(text, "TextCircular with other than one Font")
            return []
        font = fonts_here[0].visit()
        pieces = self.pieces(font, scope, {})
        if any(not isinstance(j, str) for j, _, _ in pieces):
            self.refuse(text, "InlineImage in TextCircular")
            return []
        if any(s for _, s, _ in pieces if set(s) - {"case"}):
            self.refuse(text, "decorations in TextCircular")
        characters = set()
        for _, _, c in pieces:
            characters = None if c is None or characters is None else characters | c
        lines = ["anchors.fill: parent", f"text: {' + '.join(paren(j) for j, _, _ in pieces) or q('')}", f"align: {align}",
                 f"centerX: {g['centerX']}", f"centerY: {g['centerY']}", f"radius: {self.times(g['width'], '0.5')}",
                 f"startAngle: {g['startAngle']}", f"endAngle: {g['endAngle']}"]
        if text.get("direction", "CLOCKWISE") == "COUNTER_CLOCKWISE":
            lines.append("clockwise: false")
        return block("Face.WffCircularText", lines, self.font_lines(font, scope, characters, {}))

    def bitmap_text(self, font, scope, align, vertical, js):
        a = self.attributes(font, scope, {"size": None, "color": "#FFFFFF"})
        family = font.need("family")
        for r in font.all("Reference"):
            r.visit()
            r.get("name"), r.get("source"), r.get("defaultValue")
        if family not in self.bitmap_fonts:
            raise ConversionError(f"watchface.xml:{font.line}: no BitmapFont {family}")
        if js is None:
            pieces = self.pieces(font, scope, {})
            if any(not isinstance(j, str) for j, _, _ in pieces):
                self.refuse(font, "InlineImage in a BitmapFont")
                pieces = [p for p in pieces if isinstance(p[0], str)]
            js = " + ".join(paren(j) for j, _, _ in pieces) or q("")
        constant = re.fullmatch(r'"#[0-9A-Fa-f]+"', a["color"])
        white = a["color"].upper() in ('"#FFFFFF"', '"#FFFFFFFF"')
        glyph_tint = json.loads(a["color"]) if constant and not white else None
        glyphs = f"root.{self.glyphs(family, glyph_tint)}"
        clear = self.glyphs(family, glyph_tint, font) if constant and id(font) in self.lonely else None
        if clear:
            glyphs = f"root.overWallpaper ? root.{clear} : {glyphs}"
        lines = ["anchors.fill: parent", f"text: {js}", f"glyphs: {glyphs}", f"path: root.images", f"size: {a['size']}",
                 f"align: {align}", f"verticalAlign: {vertical}"]
        spacing = font.number("letterSpacing", 0)
        if spacing:
            lines.append(f"letterSpacing: {num(spacing)}")
        if not constant:
            tints = self.option_tints(a["color"])
            if tints:
                tables = ", ".join(f"{q(o)}: root.{self.glyphs(family, color)}" for o, color in tints[1].items())
                lines = [f"glyphs: ({{ {tables} }})[{tints[0]}]" if line.startswith("glyphs:") else line for line in lines]
            else:
                for c in self.bitmap_fonts[family]["node"].all("Character", "Word"):
                    self.grey_only(c.need("resource"), c)
                lines += ["layer.enabled: true", f"layer.effect: Face.WffTint {{ tint: {a['color']} }}"]
        return block("Face.WffBitmapText", lines)

    def glyphs(self, family, tint, clear_for=None):
        """Name of the table of a bitmap font. With clear_for, of its pictures without the ground, or None if that changes none."""
        font = self.bitmap_fonts[family]
        clear = clear_for is not None
        if clear and (not self.ground or tint and self.ground != (0, 0, 0)):
            return None
        name = f"glyphs_{self.ident('glyphs', family, tint, clear)}"
        if name not in font["used"]:
            table = {}
            changed = False
            for c in font["node"].all("Character", "Word"):
                c.visit()
                found = self.image(c.need("resource"), c, tint, None, True) if clear else None
                changed = changed or bool(found)
                file, _, _ = found or self.image(c.need("resource"), c, tint)
                table[c.need("name")] = [file[4:], c.number("width"), c.number("height"), c.number("marginLeft", 0),
                                         c.number("marginTop", 0), c.number("marginRight", 0), c.number("marginBottom", 0)]
            if clear and not changed:
                return None
            font["used"][name] = table
        return name

    # --- Clocks -------------------------------------------------------------------------------

    def digital_clock(self, node, scope):
        def body(a):
            out = []
            for text in node.all("TimeText"):
                out += self.item(text, scope, lambda a, text=text: self.time_text(text, scope))
            return out
        return self.item(node, scope, body)

    def time_text(self, node, scope):
        pattern, hours = node.need("format"), node.get("hourFormat", "SYNC_TO_DEVICE")
        align, vertical = self.alignment(node)

        def source(name):
            return self.source(name, scope, node)

        def hour(twelve, padded):
            return source(("HOUR_1_12" if twelve else "HOUR_0_23") + ("_Z" if padded else ""))

        def piece(part):
            if part in ("hh", "h"):
                if hours == "SYNC_TO_DEVICE":
                    return f"(root.hour12 ? {hour(True, part == 'hh')} : {hour(False, part == 'hh')})"
                return hour(hours == "12", part == "hh")
            return source({"mm": "MINUTE_Z", "m": "MINUTE", "ss": "SECOND_Z", "s": "SECOND"}[part])

        digit = re.fullmatch(r"(hh|mm|ss)_(10|1)", pattern)
        if digit:
            js = f"{piece(digit[1])}.charAt({0 if digit[2] == '10' else 1})"
        else:
            parts = pattern.split(":")
            if not all(p in ("hh", "h", "mm", "m", "ss", "s") for p in parts):
                raise ConversionError(f"watchface.xml:{node.line}: format {pattern}")
            js = ' + ":" + '.join(piece(p) for p in parts)
            if len(parts) == 1:
                js = f"String({js})"
        font = node.first("Font", "BitmapFont")
        if font is None:
            raise ConversionError(f"watchface.xml:{node.line}: TimeText without a font")
        font.visit()
        if font.tag == "BitmapFont":
            return self.bitmap_text(font, scope, align, vertical, js)
        for r in font.all("Reference"):
            r.visit()
            r.get("name"), r.get("source"), r.get("defaultValue")
        style = {}
        for c in font.children:
            if c.tag in ("Shadow", "OutGlow", "Outline", "Underline", "StrikeThrough"):
                for _, found, _ in self.pieces(font, scope, {}) or [(None, {}, None)]:
                    style.update(found)
        return block("Text", ["anchors.fill: parent", f"text: {js}", "textFormat: Text.PlainText", f"horizontalAlignment: {align}",
                              f"verticalAlignment: {vertical}"], self.font_lines(font, scope, set("0123456789:"), style))

    def analog_clock(self, node, scope):
        def body(a):
            out = []
            for hand in node.all("HourHand", "MinuteHand", "SecondHand"):
                out += self.hand(hand, scope)
            return out
        return self.item(node, scope, body)

    def hand(self, node, scope):
        if node.tag == "HourHand":
            angle = f"{self.source('HOUR_0_11_MINUTE', scope, node)} * 30"
        elif node.tag == "MinuteHand":
            angle = f"{self.source('MINUTE', scope, node)} * 6"
            self.approximate(node, "the minute hand moves once a minute")
        else:
            sweep = node.first("Sweep")
            for tick in node.all("Tick"):
                tick.dismiss()
                self.approximate(tick, "Tick: the second hand jumps without a bounce")
            if sweep is not None:
                sweep.visit()
                rate = sweep.need("frequency")
                if rate == "SYNC_TO_DEVICE":
                    self.approximate(sweep, "Sweep SYNC_TO_DEVICE: five times a second")
                    rate = "5"
                else:
                    rate = rate if re.fullmatch("[1-9][0-9]?", rate) else "5"
                    self.approximate(sweep, f"Sweep: drawn {rate} times a second while the display is on, which costs power")
                self.clock["SECOND_MILLISECOND"] = sources.CLOCK["SECOND_MILLISECOND"]
                self.fast_rate = max(getattr(self, "fast_rate", 0), int(rate))
                angle = "root.t_SECOND_MILLISECOND * 6"
            else:
                angle = f"{self.source('SECOND', scope, node)} * 6"
        resource = node.need("resource")

        def body(a):
            tint = a["tintColor"]
            constant = bool(re.fullmatch(r'"#[0-9A-Fa-f]+"', tint))
            file, _, _ = self.image(resource, node, json.loads(tint) if constant else None)
            shown, done = q(self.name + "/" + file), False
            if tint and not constant:
                shown, done = self.tinted_source(resource, node, tint)
            lines = ["anchors.fill: parent", f"source: {shown}", "smooth: true", "antialiasing: true"]
            if tint and not constant and not done:
                lines += self.tint_lines(tint)
            return block("Image", lines)
        return self.item(node, scope, body, layer="own", turn=angle)

    # --- Complications ---------------------------------------------------------------------------

    def complication_slot(self, node, scope):
        slot = self.ident("slot", node.need("slotId"))
        if slot in self.slots:
            raise ConversionError(f"watchface.xml:{node.line}: slotId {node.need('slotId')} twice")
        tests = self.slot_options.get(node.attributes["slotId"])
        if not self.unseen_in_ambient(node) and not self.dark:
            self.ambient_slots.append((slot, tests))
        inner = Scope(slot)
        supported = node.need("supportedTypes").split()
        node.get("displayName"), node.get("isCustomizable"), node.get("name")
        for b in node.children:
            if b.tag.startswith("Bounding"):
                b.dismiss()
                self.unused(b, "bounding shapes are for the editor of Wear OS, nothing is clipped to them")
        branches, accepted = [], []
        for c in node.all("Complication"):
            c.visit()
            kind = c.need("type")
            if kind in ("PHOTO_IMAGE", "WEIGHTED_ELEMENTS"):
                c.dismiss()
                self.unused(c, f"Complication {kind}: no source of AsteroidOS has it")
                continue
            if kind != "EMPTY":
                accepted.append(kind)
            branches.append((f"complication_{slot}.type === {q(kind)}", self.children(c, inner)))
        accepted = [t for t in supported if t in accepted]
        default, preferred = self.default_source(node, slot, accepted)
        options = [""] + [s for s, types in SOURCE_TYPES.items() if types & set(accepted)]
        self.slots[slot] = {"default": default, "options": options, "title": node.get("displayName") or f"Slot {slot}",
                            "customizable": node.flag("isCustomizable", True)}
        provider = block("Face.WffProvider", [f"id: complication_{slot}", f"source: slot_{slot}.value", "data: watch", "dayNow: root.dayNow",
                                              "locale: root.locale", f"accepted: {json.dumps(accepted)}"]
                         + ([f"preferredSource: {q(preferred[0])}", f"preferredType: {q(preferred[1])}"] if preferred else []))
        lines = self.item(node, inner, lambda a: block("Item", ["anchors.fill: parent"] + (
            [f"visible: {tests}"] if tests else []), self.choice(branches)))
        return [lines[0]] + ["    " + p for p in ["readonly property QtObject provider: " + provider[0]] + provider[1:]] + lines[1:]

    def default_source(self, node, slot, accepted):
        policy = node.first("DefaultProviderPolicy")
        default, types = "", {}
        if policy is not None:
            policy.visit()
            system = policy.need("defaultSystemProvider")
            default = SYSTEM_PROVIDERS.get(system)
            types[default] = policy.get("defaultSystemProviderType")
            if default is None:
                self.approximate(policy, f"provider {system}: AsteroidOS has none, the slot is empty")
                default = ""
            for which in ("primary", "secondary"):
                provider, kind = policy.get(which + "Provider"), policy.get(which + "ProviderType")
                if not provider:
                    continue
                hint = next((s for word, s in PROVIDER_HINTS if word in provider.lower()), None)
                short = provider.split(".")[-1]
                label = SOURCE_LABELS[hint or default][0].lower()
                self.approximate(policy, f"provider {short} is of another app: {label} instead")
                if hint and which == "primary":
                    default = hint
                    types[hint] = kind
        key = f"slot{node.attributes['slotId']}"
        if key in self.defaults:
            self.unused_defaults.discard(key)
            default = self.defaults[key]
            if default and (default not in SOURCE_TYPES or not SOURCE_TYPES[default] & set(accepted)):
                raise ConversionError(f"{key} cannot show {default}")
        if default and not SOURCE_TYPES[default] & set(accepted):
            self.approximate(node, f"slot {slot} cannot show {SOURCE_LABELS[default][0].lower()} and is empty")
            default = ""
        kind = types.get(default)
        if default and kind and kind not in SOURCE_TYPES[default] & set(accepted):
            self.approximate(node, f"slot {slot}: {SOURCE_LABELS[default][0].lower()} not as {kind}")
            kind = None
        return default, (default, kind) if default and kind else None

    # --- Configurations -------------------------------------------------------------------------------

    def user_configurations(self, node):
        flavors = {}
        for f in node.all("Flavors"):
            f.visit()
            chosen = f.need("defaultValue")
            for flavor in f.all("Flavor"):
                if flavor.attributes.get("id") == chosen:
                    for c in flavor.all("Configuration"):
                        flavors[c.attributes.get("id")] = c.attributes.get("optionId")
                flavor.dismiss()
            self.approximate(f, "Flavors: the default one sets the defaults of the configurations, the others are not offered")
        for c in node.children:
            if c.tag == "Flavors":
                continue
            if c.tag == "PhotosConfiguration":
                c.dismiss()
                self.refuse(c, f"{c.tag}: {coverage.reason(c.tag)}")
                continue
            c.visit()
            name = c.need("id")
            if name in self.configurations:
                raise ConversionError(f"watchface.xml:{c.line}: configuration {name} twice")
            for a in ("icon", "highlight"):
                if c.get(a):
                    self.unused(c, f"{a} of a configuration: the settings page has only text")
            c.get("screenReaderText")
            options, colors = [], {}
            for o in c.all("ListOption", "ColorOption"):
                o.visit()
                option = o.need("id")
                options.append((option, o.get("displayName") or option))
                o.get("screenReaderText")
                if o.get("icon"):
                    self.unused(o, "icon of an option: the settings page has only text")
                if o.get("childSettingIds"):
                    self.approximate(o, "childSettingIds: every configuration is offered always")
                for slot in (o.get("complicationSlotIds") or "").split():
                    test = f"root.option_{self.ident('cfg', name)} === {q(option)}"
                    before = self.slot_options.get(slot)
                    self.slot_options[slot] = f"{before} || {test}" if before else test
                if o.tag == "ColorOption":
                    colors[option] = self.plain_colors(o)
            if c.tag == "BooleanConfiguration":
                options = [("TRUE", ("On", "Wł.")), ("FALSE", ("Off", "Wył."))]
            default = c.need("defaultValue")
            default = default.upper() if c.tag == "BooleanConfiguration" else default
            default = flavors.get(name, default)
            if name in self.defaults:
                self.unused_defaults.discard(name)
                default = self.defaults[name]
            if default not in [o for o, _ in options]:
                raise ConversionError(f"watchface.xml:{c.line}: {name} has no option {default}")
            self.configurations[name] = {
                "id": name, "kind": {"ColorConfiguration": "color"}.get(c.tag, "list"), "title": c.need("displayName"),
                "default": default, "options": options, "colors": colors,
                "count": min((len(v) for v in colors.values()), default=0)}

    def plain_colors(self, option):
        colors = option.need("colors").split()
        for c in colors:
            if c.startswith("["):
                raise ConversionError(f"watchface.xml:{option.line}: {c} as the colour of an option")
        return [json.loads(self.color(c, Scope(), option)) for c in colors]

    def label(self, text):
        """JavaScript of a label: a string resource, one of ours in two languages, or text"""
        if isinstance(text, tuple):
            return f"root.say({q(text[0])}, {q(text[1])})"
        return self.literal(text)[1]

    # --- The whole ----------------------------------------------------------------------------------------

    def emit(self):
        root = parse(self.face.xml)
        if root.tag != "WatchFace":
            raise ConversionError("watchface.xml has no WatchFace")
        coverage.check(root, self.report)
        self.effects = False
        root.visit()
        self.width, self.height = int(root.number("width")), int(root.number("height"))
        clip = root.get("clipShape", "CIRCLE")
        radii = root.get("cornerRadiusX"), root.get("cornerRadiusY")
        if clip == "RECTANGLE" and any(radii):
            self.approximate(root, "clipShape: the corners are not rounded")
        for m in root.all("Metadata"):
            m.visit()
            key, value = m.need("key"), m.need("value")
            if key == "STEP_GOAL" and re.fullmatch("[1-9][0-9]{0,6}", value):
                self.step_goal = int(value)
            else:
                self.unused(m, f"Metadata {key}")
        for c in root.all("UserConfigurations"):
            self.user_configurations(c.visit())
        for f in root.all("BitmapFonts"):
            f.visit()
            for b in f.all("BitmapFont"):
                b.visit()
                self.bitmap_fonts[b.need("name")] = {"node": b, "used": {}}
        self.collect_references(root, None)
        scene = root.first("Scene")
        if scene is None:
            raise ConversionError("watchface.xml has no Scene")
        scene.visit()
        a = self.attributes(scene, Scope(), {"backgroundColor": "#FF000000"})
        content = self.on_ground(scene, a["backgroundColor"])
        for t in scene.all("Transform", "Variant", "Reference"):
            if not t.visited:
                t.dismiss()
                if t.tag != "Reference":
                    self.refuse(t, f"{t.tag} of the Scene")
        for name, font in self.bitmap_fonts.items():
            if not font["used"]:
                font["node"].dismiss()
                self.unused(font["node"], f"BitmapFont {name} is used nowhere")
        coverage.complete(root, self.report)
        if self.unused_defaults:
            raise ConversionError(f"the face has no {', '.join(sorted(self.unused_defaults))}")
        self.write_fonts()
        self.files[f"{self.name}.qml"] = "\n".join(self.document(a["backgroundColor"], content, scene)).encode() + b"\n"
        self.ambient_file(scene)
        return self.files

    def ambient_file(self, scene):
        """The file for the display hardware, where the face is of the kind"""
        self.ambient_reason = None
        try:
            files, brightest = ambient.build(self, scene)
        except ambient.Cannot as e:
            self.ambient_reason = str(e)
            self.report.note(e.line, f"no ambient.json for the display hardware: {e}")
            return
        self.files.update(files)
        if brightest > ambient.WARNED:
            self.report.note(0, f"ambient mode lights {round(brightest * 100)} % of the screen")

    def on_ground(self, scene, color):
        """The content of the scene. What of it is only its background can give way to the wallpaper."""
        constant = re.fullmatch(r'"(#[0-9A-Fa-f]+)"', color)
        self.ground = ground.rgb(constant[1]) if constant else None
        # What may be painted over in, also if it is a colour of a configuration
        paint = self.ground or scene.attributes.get("backgroundColor", "").strip()
        nodes = [c for c in scene.children if c.tag in DRAWN]
        below, default = [], "wallpaper"
        masked = any(n.attributes.get("renderMode", "SOURCE") != "SOURCE" for n in nodes)
        if masked:
            self.approximate(scene, "masks of the scene: the face keeps its own background by default")
            default = "own"
        while nodes and not masked:
            kind = ground.kind(nodes[0], self.width, self.height, self.face.images)
            if not kind:
                break
            below.append(nodes.pop(0))
            # What hides something does so in the colour that is seen
            shape = next((c for c in below[-1].children if c.tag in ground.SHAPES), None)
            paint = shape.first("Fill").attributes.get("color", "").strip() if kind == "plain" else None
            self.ground = paint = (ground.rgb(paint) or paint) if paint else None
            if isinstance(self.ground, str):
                self.ground = None
            if kind == "picture":
                default = "own"
        for n in nodes:
            for shape in (ground.hiding(n, paint, self.width * self.height, self.face.images) if paint else ()):
                self.approximate(shape, f"{shape.tag} in the colour of the background hides what is below it: not over the wallpaper, "
                                        "so the face keeps its own background by default")
                default = "own"
        inner = nodes[0] if nodes else None
        while inner is not None and inner.tag in ("Group", "ListConfiguration", "BooleanConfiguration", "Condition", "ListOption",
                                                  "BooleanOption", "Compare", "Default") and not ground.never_bright(inner):
            inner = next((c for c in inner.children if c.tag in DRAWN + ("ListOption", "BooleanOption", "Compare", "Default")), None)
        if inner is not None and ground.kind(inner, self.width, self.height, self.face.images):
            self.approximate(inner, f"a background inside of a {nodes[0].tag} is always shown, the wallpaper never")
            default = "own"
        self.lonely = ground.lonely(nodes, self.face.strings, {n: f["node"] for n, f in self.bitmap_fonts.items()})
        self.background = self.background or default
        out = []
        if below:
            out = block("Item", ["anchors.fill: parent", "visible: root.ownBackground || root.ambient"], self.drawn(below, Scope()))
        return out + self.drawn(nodes, Scope())

    def collect_references(self, node, slot):
        if node.tag == "ComplicationSlot":
            slot = self.ident("slot", node.attributes.get("slotId", ""))
        for r in node.all("Reference"):
            name, source = r.need("name"), r.need("source")
            if name in self.references:
                raise ConversionError(f"watchface.xml:{r.line}: Reference {name} twice")
            if source not in coverage.NAMES["elements"].get(node.tag, {}):
                raise ConversionError(f"watchface.xml:{r.line}: {node.tag} has no {source}")
            if len(self.references) >= MOST_REFERENCES:
                raise ConversionError("too many References")
            self.references[name] = (node, source, r.get("defaultValue"), slot)
        for c in node.children:
            self.collect_references(c, slot)

    def write_fonts(self):
        for name, (_, characters) in self.fonts.items():
            family = f"{self.name} {name}"
            wanted = None if characters is None else characters | {" "}
            self.files[f"fonts/{self.ident('font', name)}.ttf"] = fonts.convert(self.face.fonts[name], family, wanted)

    def document(self, background, content, scene):
        rows, values = [], []
        for c in self.configurations.values():
            values += block("ConfigurationValue", [f"id: cfg_{self.ident('cfg', c['id'])}",
                                                   f"key: {q(f'{DEFAULT_PATH}/{self.name}/' + self.ident('cfg', c['id']))}",
                                                   f"defaultValue: {q(c['default'])}"])
            options = ", ".join(f"{{ id: {q(o)}, label: {self.label(text)} }}" for o, text in c["options"])
            rows.append(f"{{ title: {self.label(c['title'])}, config: cfg_{self.ident('cfg', c['id'])}, options: [{options}] }}")
        for slot, s in self.slots.items():
            values += block("ConfigurationValue", [f"id: slot_{slot}", f"key: {q(f'{DEFAULT_PATH}/{self.name}/slot/{slot}')}",
                                                   f"defaultValue: {q(s['default'])}"])
            if s["customizable"]:
                options = ", ".join(f"{{ id: {q(o)}, label: {self.label(SOURCE_LABELS[o])} }}" for o in s["options"])
                rows.append(f"{{ title: {self.label(s['title'])}, config: slot_{slot}, options: [{options}] }}")
        imports = ["import QtQuick", "import QtQuick.Effects", "import QtQuick.Shapes", "import Nemo.Configuration"]
        imports = [i for i in imports if "Effects" not in i or self.effects]
        text = "\n".join(content)
        imports = [i for i in imports if "Shapes" not in i or "ShapePath" in text or "Gradient {" in text]
        out = [f"// Converted from the Watch Face Format by wff2asteroid"] + imports
        out += [f'import "{self.name}" as Face', f'import "{self.name}/wff.js" as Wff', ""]
        body = ["id: root", "", f"property bool ambient: displayAmbient",
                "readonly property bool hour12: use12H.value === true",
                "readonly property bool live: typeof desktop !== \"undefined\"",
                "readonly property var locale: Qt.locale()",
                "readonly property bool ownBackground: background.value === \"own\"",
                "readonly property bool overWallpaper: !ownBackground && !ambient",
                f"readonly property url images: Qt.resolvedUrl({q(self.name + '/img/')})"]
        body += self.clock_lines()
        for c in self.configurations.values():
            name = self.ident("cfg", c["id"])
            # The stored value may be of another version of the face
            body.append(f"readonly property string option_{name}: {json.dumps([o for o, _ in c['options']], ensure_ascii=False)}.indexOf(cfg_{name}.value) "
                        f">= 0 ? cfg_{name}.value : {q(c['default'])}")
            if c["kind"] == "color":
                table = ", ".join(f"{q(o)}: {json.dumps(v)}" for o, v in c["colors"].items())
                body.append(f"readonly property var colors_{name}: ({{ {table} }})[option_{name}]")
        body += self.reference_lines
        for font in self.bitmap_fonts.values():
            for name, table in font["used"].items():
                body.append(f"readonly property var {name}: ({json.dumps(table, ensure_ascii=False)})")
        if self.strings:
            table = {n: self.face.strings[n] for n in sorted(self.strings)}
            body.append(f"readonly property var strings: ({json.dumps(table, ensure_ascii=False)})")
        values += block("ConfigurationValue", ["id: background", f"key: {q(f'{DEFAULT_PATH}/{self.name}/scene/background')}",
                                               f"defaultValue: {q(self.background)}"])
        labels = {"wallpaper": ("Wallpaper", "Tapeta"), "own": ("Of the face", "Tarczy")}
        options = ", ".join(f"{{ id: {q(o)}, label: {self.label(labels[o])} }}" for o in ("wallpaper", "own"))
        rows.append(f"{{ title: {self.label(('Background', 'Tło'))}, config: background, options: [{options}] }}")
        if self.hours:
            values += block("ConfigurationValue", ["id: hourWidth", f"key: {q(f'{DEFAULT_PATH}/{self.name}/scene/hours')}", 'defaultValue: "1"'])
            options = ", ".join(f'{{ id: "{o}", label: {self.label(text)} }}' for o, text in (
                ("1", ("The next hours", "Kolejne godziny")), ("3", ("Every three hours", "Co trzy godziny"))))
            rows.append(f"{{ title: {self.label(('Forecast', 'Prognoza'))}, config: hourWidth, options: [{options}] }}")
        stepping = "steps" in self.needs or any("steps" in v["options"] for v in self.slots.values())
        if stepping:
            goals = sorted({4000, 6000, 8000, 10000, 12000, 15000, 20000} | ({self.step_goal} if self.step_goal else set()))
            values += block("ConfigurationValue", ["id: stepGoal", f'key: "{SHARED_PATH}/steps/goal"',
                                                   f'defaultValue: "{self.step_goal or 10000}"'])
            options = ", ".join(f'{{ id: "{g}", label: "{g}" }}' for g in goals)
            rows.append(f"{{ title: {self.label(('Step goal', 'Cel kroków'))}, config: stepGoal, options: [{options}] }}")
        if rows:
            body += ["property Component settingsPage: settingsComponent"]
        if self.strings:
            body += ["", "function tr(name) { return Wff.translate(strings, name, locale.name) }"]
        body += ["", "function say(english, polish) { return /^pl/.test(locale.name) ? polish : english }"]
        body += ["", "anchors.fill: parent"]
        boxes = self.in_ambient(scene)
        body += self.burn_in(boxes)
        if rows:
            body += [""] + block("Component", ["id: settingsComponent", ""],
                                 block("Face.WffSettings", ["rows: ["] + [f"    {r}," for r in rows[:-1]] + [f"    {rows[-1]}", "]"]))
        body += [""] + values
        steps = [s for s, v in self.slots.items()]

        def wants(source, need):
            tests = [f"slot_{s}.value === {q(source)}" for s in steps]
            return " || ".join((["true"] if need in self.needs else []) + tests) or "false"
        body += [""] + block("Face.WffData", [
            "id: watch", "live: root.live", "shown: root.visible", "ambient: root.ambient", "minuteNow: root.minuteNow",
            f"wantSteps: {wants('steps', 'steps')}", f"wantHeartRate: {wants('heart-rate', 'heartRate')}",
            "stepsInAmbient: " + (" || ".join(sorted(self.ambient_steps) + [
                f"slot_{s}.value === {q('steps')}" + (f" && ({t})" if t else "") for s, t in self.ambient_slots]) or "false"),
            f"wantNotifications: {wants('notifications', 'notifications')}"]
            + (["stepGoal: stepGoal.value"] if stepping else [])
            + (["hourWidth: hourWidth.value"] if self.hours else []))
        for name, (font, _) in self.fonts.items():
            body += block("FontLoader", [f"id: {font}", f"source: {q(f'{self.name}/fonts/{self.ident('font', name)}.ttf')}"])
        stage = [f"width: {self.width}", f"height: {self.height}", "anchors.centerIn: parent",
                 f"scale: Math.min(root.width / {self.width}, root.height / {self.height})"]
        body += [""] + block("Rectangle", ["anchors.fill: parent", f"color: {background}", "visible: root.ownBackground || root.ambient"])
        body += block("Item", stage, "", content)
        return out + block("Item", body)

    def clock_lines(self):
        ticks = {t for t, _, _ in self.clock.values()}
        lines = ["readonly property var now: wallClock.time"]
        # A day and a minute are numbers that stay the same, so nothing below them is evaluated again
        lines += ["readonly property real minuteStamp: Math.floor(now.getTime() / 60000)",
                  "readonly property var minuteNow: new Date(minuteStamp * 60000)",
                  "readonly property int dayStamp: minuteNow.getFullYear() * 10000 + minuteNow.getMonth() * 100 + minuteNow.getDate()",
                  "readonly property var dayNow: new Date(Math.floor(dayStamp / 10000), Math.floor(dayStamp / 100) % 100, dayStamp % 100)"]
        if "fast" in ticks:
            lines.append("property var fastNow: now")
        for name, (_, kind, js) in sorted(self.clock.items()):
            js = re.sub(r"\b(fastNow|now|minuteNow|dayNow|locale|hour12)\b(?!\()", r"root.\1", js)
            lines.append(f"readonly property {kind} t_{name}: {js}")
        if "fast" in ticks:
            rate = getattr(self, "fast_rate", 0)
            if "MILLISECOND" in self.clock or not rate:
                rate = max(rate, 15)
            lines += block("Timer", [f"interval: {1000 // rate}", "repeat: true", "running: root.visible && !root.ambient && root.live",
                                     "onTriggered: root.fastNow = new Date()"])
        return lines

    def in_ambient(self, scene):
        """Boxes of what can be seen in ambient mode"""
        boxes = []

        def walk(node, x, y):
            if self.unseen_in_ambient(node):
                return
            if node.tag != "Scene":
                x += float_or(node.attributes.get("x"), 0)
                y += float_or(node.attributes.get("y"), 0)
            if node.tag in ("PartText", "PartImage", "PartDraw", "TimeText", "AnalogClock"):
                boxes.append((x, y, x + float_or(node.attributes.get("width"), 0), y + float_or(node.attributes.get("height"), 0)))
                return
            for c in node.children:
                if c.tag in DRAWN + ("TimeText", "Compare", "Default", "ListOption", "BooleanOption", "Complication"):
                    walk(c, x, y)
        walk(scene, 0, 0)
        return boxes

    def burn_in(self, boxes):
        """Tell the launcher which part of the screen the ambient content needs, so that it may move it the most"""
        if not boxes:
            return []
        x0, y0 = max(0, min(b[0] for b in boxes)), max(0, min(b[1] for b in boxes))
        x1, y1 = min(self.width, max(b[2] for b in boxes)), min(self.height, max(b[3] for b in boxes))
        return block("function reserve()", [
            "if (width <= 0 || height <= 0 || typeof burnInProtectionManager === \"undefined\"",
            "        || !burnInProtectionManager.setActiveWatchFaceArea)", "    return",
            f"var s = Math.min(width / {self.width}, height / {self.height})",
            f"var x = (width - {self.width} * s) / 2, y = (height - {self.height} * s) / 2",
            f"burnInProtectionManager.setActiveWatchFaceArea(x + {num(x0)} * s, y + {num(y0)} * s, {num(x1 - x0)} * s, {num(y1 - y0)} * s)"]) + [
            "Component.onCompleted: reserve()", "onWidthChanged: reserve()", "onHeightChanged: reserve()"]


def float_or(text, default):
    try:
        return to_float(text or "")
    except (TypeError, ValueError):
        return default


def arc_box(cx, cy, r, half, start, end):
    """The box of a stroked arc with round ends"""
    angles = [start, end] + [a for a in range(-720, 1081, 90) if start < a < end]
    if end - start >= 360:
        angles = [0, 90, 180, 270]
    xs = [cx + r * math.sin(math.radians(a)) for a in angles]
    ys = [cy - r * math.cos(math.radians(a)) for a in angles]
    return min(xs) - half, min(ys) - half, max(xs) + half, max(ys) + half
