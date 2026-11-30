# SPDX-License-Identifier: GPL-3.0-or-later
"""Faces over the wallpaper, and those that keep a background of their own."""
import io
import unittest

from PIL import Image, ImageDraw

import facekit
from facekit import convert, part, watchface
from test_render import render
from wff2asteroid import ground, preview

KEY = "/org/asteroidos/watchfaces/test/scene/background"
DOT = part('<Rectangle x="200" y="200" width="50" height="50"><Fill color="#ff0000"/></Rectangle>')
LIGHT, DARK, BLACK, RED = (240, 240, 240), (16, 24, 48), (0, 0, 0), (255, 0, 0)


def full(fill='<Fill color="#0000ff"/>', tag="Rectangle", **kw):
    return part(f'<{tag} x="0" y="0" width="450" height="450">{fill}</{tag}>', **kw)


def scene(content, color="#ff000000", head=""):
    return f'<WatchFace width="450" height="450">{head}<Scene backgroundColor="{color}">{content}</Scene></WatchFace>'


def default(xml, **kw):
    text = convert(xml, **kw)[0]["test.qml"].decode()
    at = text.index("/scene/background")
    return text[at:text.index("}", at)].split('defaultValue: "')[1].split('"')[0]


def png(picture):
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


class Background(unittest.TestCase):
    def pictures(self, xml, states, **kw):
        pictures, said, _ = render(xml, states, **kw)
        self.assertEqual(said, [])
        return pictures

    def test_plain_background_gives_way(self):
        for color in ("#ff000000", "#ff0000ff", "[CONFIGURATION.c.0]"):
            head = ('<UserConfigurations><ColorConfiguration id="c" displayName="c" defaultValue="o"><ColorOption id="o" colors="#ffff00"/>'
                    "</ColorConfiguration></UserConfigurations>")
            own = {"#ff000000": BLACK, "#ff0000ff": (0, 0, 255)}.get(color, (255, 255, 0))
            with self.subTest(color):
                light, dark, busy, kept, ambient = self.pictures(scene(DOT, color, head), [
                    {"wallpaper": "light"}, {"wallpaper": "dark"}, {"wallpaper": "busy"}, {"wallpaper": "light", "conf": {KEY: "own"}},
                    {"wallpaper": "light", "ambient": True}])
                self.assertEqual([p.getpixel((20, 20)) for p in (light, dark, kept, ambient)], [LIGHT, DARK, own, own])
                self.assertEqual({p.getpixel((225, 225)) for p in (light, dark, busy, kept, ambient)}, {RED})
                self.assertGreater(len(busy.getcolors(100000)), 50)

    def test_first_plain_shapes_are_background_too(self):
        for first in (full(), full(tag="Ellipse"), full() + full('<Fill color="#00ff00"/>'),
                      part('<Rectangle x="-10" y="-10" width="500" height="500"><Fill color="#0000ff"/></Rectangle>')):
            p, kept = self.pictures(scene(first + DOT), [{"wallpaper": "light"}, {"wallpaper": "light", "conf": {KEY: "own"}}])
            self.assertEqual((p.getpixel((20, 100)), p.getpixel((225, 225))), (LIGHT, RED))
            self.assertNotEqual(kept.getpixel((100, 225)), LIGHT)

    def test_others_are_not(self):
        half = part('<Rectangle x="0" y="0" width="450" height="200"><Fill color="#0000ff"/></Rectangle>')
        for content in (half + DOT, DOT + full(), full(alpha=128), full(angle=45), full('<Fill color="#0000ff"/><Stroke color="#ffffff" thickness="4"/>'),
                        full('<Fill color="#800000ff"/>')):
            with self.subTest(content):
                self.assertEqual(ground.kind(facekit_first(content), 450, 450, {}), None)

    def test_pictures_and_gradients_stay(self):
        gradient = full('<Fill color="#ffffff"><LinearGradient startX="0" startY="0" endX="450" endY="0" colors="#ff0000 #0000ff" positions="0 1"/></Fill>')
        photo = part('<Image resource="photo"/>', "PartImage")
        images = {"photo": (".png", facekit.picture(450, 450, "#00ff00"))}
        for content in (gradient, photo):
            with self.subTest(content):
                self.assertEqual(default(scene(content + DOT), images=images), "own")
                own, given = self.pictures(scene(content + DOT), [{"wallpaper": "light"}, {"wallpaper": "light", "conf": {KEY: "wallpaper"}}], images=images)
                self.assertNotEqual(own.getpixel((225, 20)), LIGHT)
                self.assertEqual((given.getpixel((225, 20)), given.getpixel((225, 225))), (LIGHT, RED))

    def test_a_dial_with_holes_is_no_background(self):
        dial = Image.new("RGBA", (450, 450))
        ImageDraw.Draw(dial).ellipse((10, 10, 440, 440), outline="white", width=5)
        images = {"dial": (".png", png(dial))}
        self.assertEqual(default(scene(part('<Image resource="dial"/>', "PartImage") + DOT), images=images), "wallpaper")

    def test_choice_of_the_command_line(self):
        from wff2asteroid import emit, report
        for chosen in ("own", "wallpaper"):
            files = emit.Emitter(facekit.face(scene(DOT)), "test", report.Report(), None, False, chosen).emit()
            self.assertIn(f'defaultValue: "{chosen}"', files["test.qml"].decode())

    def test_in_the_settings(self):
        text = convert(scene(DOT))[0]["test.qml"].decode()
        self.assertIn('config: background, options: [{ id: "wallpaper"', text)
        head = ('<UserConfigurations><ListConfiguration id="background" displayName="b" defaultValue="a"><ListOption id="a"/></ListConfiguration>'
                '<ListConfiguration id="scene" displayName="b" defaultValue="a"><ListOption id="a"/></ListConfiguration></UserConfigurations>')
        p, settings = self.pictures(scene(DOT, head=head), [{"wallpaper": "light"}, {"settings": True}])
        self.assertEqual(p.getpixel((20, 20)), LIGHT)


def facekit_first(content):
    from wff2asteroid import tree
    return tree.parse(scene(content).encode()).first("Scene").children[0]


class Hiding(unittest.TestCase):
    COVER = part('<Rectangle x="200" y="200" width="50" height="50"><Fill color="{}"/></Rectangle>')

    def test_what_hides_keeps_the_background(self):
        for cover in (self.COVER.format("#000000"), self.COVER.format("#FF000000"),
                      f'<Group name="g" x="0" y="0" width="450" height="450">{self.COVER.format("#000000")}</Group>',
                      part('<Arc centerX="225" centerY="225" width="200" height="200" startAngle="0" endAngle="90"><Stroke color="#000000" thickness="20"/></Arc>')):
            with self.subTest(cover):
                xml = scene(DOT + cover)
                self.assertEqual(default(xml), "own")
                self.assertTrue(any("hides" in e.message for e in convert(xml)[1]))
        (p,), said, _ = render(scene(DOT + self.COVER.format("#000000")), [{"wallpaper": "light"}])
        self.assertEqual((said, p.getcolors()), ([], [(450 * 450, BLACK)]))

    def test_what_does_not(self):
        for cover in (self.COVER.format("#111111"), self.COVER.format("#80000000"),
                      part('<Rectangle x="200" y="200" width="20" height="20"><Fill color="#000000"/></Rectangle>'),
                      self.COVER.format("#000000").replace("<PartDraw", '<PartDraw alpha="0"'),
                      f'<Group name="g" x="0" y="0" width="450" height="450" alpha="0"><Variant mode="AMBIENT" target="alpha" value="255"/>{self.COVER.format("#000000")}</Group>'):
            with self.subTest(cover):
                self.assertEqual(default(scene(DOT + cover)), "wallpaper")

    def test_the_colour_of_the_ground_counts(self):
        self.assertEqual(default(scene(DOT + self.COVER.format("#0000ff"), "#ff0000ff")), "own")
        self.assertEqual(default(scene(full('<Fill color="#00ff00"/>') + DOT + self.COVER.format("#00ff00"))), "own")
        self.assertEqual(default(scene(DOT + self.COVER.format("#000000"), "#ff0000ff")), "wallpaper")

    def test_covers_of_every_kind(self):
        head = ('<UserConfigurations><ColorConfiguration id="c" displayName="c" defaultValue="o"><ColorOption id="o" colors="#0000ff"/>'
                "</ColorConfiguration></UserConfigurations>")
        theme = self.COVER.format("[CONFIGURATION.c.0]")
        self.assertEqual(default(scene(DOT + theme, "[CONFIGURATION.c.0]", head)), "own")
        self.assertEqual(default(scene(full('<Fill color="[CONFIGURATION.c.0]"/>') + DOT + theme, head=head)), "own")
        images = {"black": (".png", facekit.picture(50, 50, "black"))}
        for cover in (part('<Rectangle x="200" y="200" width="1" height="50"><Fill color="#000000"/><Transform target="width" value="50"/></Rectangle>'),
                      part('<Rectangle x="200" y="200" width="50" height="50"><Fill color="#ffffff"><Transform target="color" value="#000000"/></Fill></Rectangle>'),
                      part('<Arc centerX="225" centerY="225" width="200" height="200" startAngle="0" endAngle="90"><Stroke color="#000000" thickness="1">'
                           '<Transform target="thickness" value="20"/></Stroke></Arc>'),
                      part('<Image resource="black"/>', "PartImage", x=200, y=200, width=50, height=50), self.COVER.format("#010101")):
            with self.subTest(cover):
                self.assertEqual(default(scene(DOT + cover), images=images), "own")

    def test_tinted_background_is_none(self):
        self.assertIsNone(ground.kind(facekit_first(full('<Fill color="#ffffff"/>', tintColor="#ff000000")), 450, 450, {}))

    def test_masks_of_the_scene(self):
        xml = scene(full() + part('<Ellipse x="125" y="125" width="200" height="200"><Fill color="#ffffff"/></Ellipse>', renderMode="MASK") + DOT)
        self.assertEqual(default(xml), "own")
        (own, over), said, _ = render(xml, [{"wallpaper": "light"}, {"wallpaper": "light", "conf": {KEY: "wallpaper"}}])
        self.assertEqual(said, [])
        self.assertEqual([own.getpixel(p) for p in ((20, 20), (225, 150), (225, 225))], [BLACK, (0, 0, 255), RED])
        self.assertEqual([over.getpixel(p) for p in ((20, 20), (225, 150), (225, 225))], [LIGHT, (0, 0, 255), RED])

    def test_background_inside_of_something(self):
        for xml in (scene(f'<Group name="g" x="0" y="0" width="450" height="450">{full()}</Group>' + DOT),
                    scene(f'<ListConfiguration id="l"><ListOption id="a">{full()}</ListOption></ListConfiguration>' + DOT,
                          head='<UserConfigurations><ListConfiguration id="l" displayName="l" defaultValue="a"><ListOption id="a"/></ListConfiguration></UserConfigurations>')):
            self.assertEqual(default(xml), "own")
            self.assertTrue(any("always shown" in e.message for e in convert(xml)[1]))

    def test_in_ambient_it_still_hides(self):
        xml = scene(DOT + '<Group name="g" x="0" y="0" width="450" height="450" alpha="0"><Variant mode="AMBIENT" target="alpha" value="255"/>'
                    + self.COVER.format("#000000") + "</Group>")
        (bright, dark), _, _ = render(xml, [{"wallpaper": "light"}, {"wallpaper": "light", "ambient": True}])
        self.assertEqual((bright.getpixel((225, 225)), dark.getpixel((225, 225))), (RED, BLACK))


class Icons(unittest.TestCase):
    def icon(self, inside="black", ink="#d0d4d6", size=96):
        big = Image.new("RGBA", (size * 4, size * 4))
        ImageDraw.Draw(big).ellipse((40, 40, size * 4 - 40, size * 4 - 40), fill=inside, outline=ink, width=24)
        return big.resize((size, size), Image.LANCZOS)

    def test_ground_in_an_icon_is_taken_out(self):
        images = {"i": (".png", png(self.icon()))}
        xml = scene(part('<Image resource="i"/>', "PartImage", x=100, y=100, width=96, height=96))
        (light, own), said, _ = render(xml, [{"wallpaper": "light"}, {"conf": {KEY: "own"}}], images=images)
        self.assertEqual(said, [])
        self.assertEqual(light.getpixel((148, 148)), LIGHT)
        # On its own ground as it was
        before = Image.new("RGBA", (450, 450), "black")
        before.alpha_composite(self.icon(), (100, 100))
        changed = sum(1 for a, b in zip(own.tobytes(), before.convert("RGB").tobytes()) if abs(a - b) > 6)
        self.assertEqual(changed, 0)

    def test_no_dark_seam_on_a_light_wallpaper(self):
        images = {"i": (".png", png(self.icon(ink="#ffffff")))}
        (p,), _, _ = render(scene(part('<Image resource="i"/>', "PartImage", x=100, y=100, width=96, height=96)), [{"wallpaper": "light"}], images=images)
        self.assertGreater(min(p.tobytes()), 225)

    def test_only_where_nothing_is_below(self):
        images = {"i": (".png", png(self.icon())), "dial": (".png", facekit.picture(450, 450, "white"))}
        icon = part('<Image resource="i"/>', "PartImage", x=100, y=100, width=96, height=96)
        white = part('<Rectangle x="100" y="100" width="96" height="96"><Fill color="#ffffff"/></Rectangle>')
        arc = part('<Arc centerX="225" centerY="225" width="{}" height="{}" startAngle="0" endAngle="90"><Stroke color="#ffffff" thickness="10"/></Arc>')
        choice = ('<Condition><Expressions><Expression name="e">[SECOND] &lt; 100</Expression></Expressions><Compare expression="e">' + icon
                  + "</Compare><Default>" + icon + "</Default></Condition>")
        spin = ('<Group name="g" x="0" y="0" width="450" height="450"><Transform target="angle" value="[SECOND]"/>'
                + part('<Rectangle x="{}" y="5" width="10" height="10"><Fill color="#ffffff"/></Rectangle>') + "</Group>")
        for before, below, clear in (("", icon, True), (white, icon, False), (arc.format(400, 400), icon, True), (arc.format(200, 200), icon, False),
                                     ("", choice, True), (spin.format(220), icon, True), (spin.format(130).replace('y="5"', 'y="130"'), icon, False),
                                     (f'<Group name="g" x="300" y="300" width="96" height="96">{white.replace("100", "0")}</Group>', icon, True),
                                     (f'<Group name="g" x="50" y="50" width="450" height="450">{white}</Group>', icon, False)):
            with self.subTest((before, clear)):
                text = convert(scene(before + below), images=images)[0]["test.qml"].decode()
                self.assertEqual("root.overWallpaper ?" in text, clear)
        hands = part('<HourHand x="215" y="125" width="20" height="100" pivotX="0.5" pivotY="1" resource="dial"/>', "AnalogClock")
        text = '<Text align="START" {}><Font family="box" size="{}" color="#ff0000">xxxxxxxxxxxx</Font></Text>'
        digits = part('<TimeText x="0" y="{}" width="50" height="40" format="hh:mm"><Font family="box" size="60"/></TimeText>', "DigitalClock")
        at_three = part('<Image resource="i"/>', "PartImage", x=250, y=180, width=96, height=96)
        for before, below, clear in ((hands, at_three, False), (hands, icon.replace('x="100"', 'x="0"').replace('y="100"', 'y="0"'), True),
                                     (part(text.format("", 60), "PartText", x=0, y=120, width=50, height=40), icon, False),
                                     (part(text.format('ellipsis="TRUE"', 30), "PartText", x=0, y=120, width=50, height=40), icon, True),
                                     (part(text.format("", 30), "PartText", x=0, y=20, width=50, height=40), icon, True),
                                     (part('<Text align="START"><Font family="box" size="20"><Template>%s°<Parameter expression="[DAY]"/></Template></Font></Text>',
                                           "PartText", x=0, y=120, width=50, height=40), icon, False),
                                     (part('<Text align="START"><Font family="box" size="12"><Template>%s°<Parameter expression="[DAY]"/></Template></Font></Text>',
                                           "PartText", x=0, y=120, width=50, height=40), icon, True),
                                     (part('<Text align="START"><Font family="box" size="12"><Template>%s<Parameter expression="[MONTH_F]"/></Template></Font></Text>',
                                           "PartText", x=0, y=120, width=50, height=40), icon, False),
                                     (part('<Text><Font family="box" size="20">x</Font></Text>', "PartText", x=0, y=150, width=450, height=80), icon, False),
                                     (part('<Text><Font family="box" size="20">x</Font></Text>', "PartText", x=0, y=170, width=450, height=100), icon, True),
                                     (digits.format(130), icon, False), (digits.format(250), icon, True),
                                     (f'<Group name="g" x="0" y="0" width="450" height="450">{icon.replace("<PartImage", "<PartImage renderMode=@MASK@").replace("@", chr(34))}'
                                      f'{white}</Group>', "", False)):
            with self.subTest((before, clear)):
                text_of = convert(scene(before + below), images=images)[0]["test.qml"].decode()
                self.assertEqual("root.overWallpaper ?" in text_of, clear)
        head = '<BitmapFonts><BitmapFont name="b"><Word name="1" resource="i" width="{}" height="40"/></BitmapFont></BitmapFonts>'
        plain = '<Text align="START"><Font family="box" size="10">{}</Font></Text>'
        value = '<Template>{}<Parameter expression="{}"/></Template>'
        bitmap = '<Text align="START"><BitmapFont family="b" size="30"><Template>%s<Parameter expression="[DAY]"/></Template></BitmapFont></Text>'
        for content, width, clear in ((plain.format("t"), 1, False), (plain.format("@string/t"), 1, False), (plain.format("u"), 1, True),
                                      (plain.format(value.format("%s", "[DAY]")), 1, True), (plain.format(value.format("%d", "[SECOND] &gt; 1 ? [DAY] : 0")), 1, True),
                                      (plain.format(value.format("%s", "[BATTERY_PERCENT] / 7")), 1, False), (plain.format(value.format("%f", "[DAY]")), 1, False),
                                      (plain.format(value.format("%30d", "[DAY]")), 1, False), (plain.format(value.format("%s", "'mmmmmmmmmmmmmm'")), 1, False),
                                      (bitmap, 40, True), (bitmap, 400, False)):
            with self.subTest((content, width)):
                xml = scene(part(content, "PartText", x=0, y=120, width=50, height=40) + icon, head=head.format(width))
                text_of = convert(xml, images=images, strings={"t": {"": "x" * 20}})[0]["test.qml"].decode()
                self.assertEqual("root.overWallpaper ? \"test/img/" in text_of, clear)
        (light, own, ambient), _, _ = render(scene(white + icon), [{"wallpaper": "light"}, {"conf": {KEY: "own"}}, {"ambient": True}], images=images)
        self.assertEqual([p.getpixel((148, 148)) for p in (light, own, ambient)], [BLACK] * 3)
        hand = '<HourHand x="200" y="100" width="50" height="150" pivotX="0.5" pivotY="1" resource="i"/>'
        (p,), _, _ = render(scene(part('<Image resource="dial"/>', "PartImage") + part(hand, "AnalogClock")), [{"time": "2026-11-30T12:00:00"}], images=images)
        self.assertEqual(p.getpixel((225, 175)), BLACK)

    def test_ambient_and_own_have_the_pictures_as_they_are(self):
        images = {"i": (".png", png(self.icon()))}
        files, _ = convert(scene(part('<Image resource="i"/>', "PartImage", x=100, y=100, width=96, height=96)), images=images)
        self.assertEqual(files["img/i.png"], images["i"][1])
        self.assertEqual(len([f for f in files if f.startswith("img/")]), 2)

    def test_shades_stay(self):
        shades = Image.linear_gradient("L").resize((96, 96)).convert("RGBA")
        self.assertIsNone(ground.without(shades, (0, 0, 0)))
        soft = Image.radial_gradient("L").resize((96, 96)).convert("RGBA")
        self.assertIsNone(ground.without(soft, (0, 0, 0)))

    def test_pictures_stay(self):
        coloured = self.icon(ink="#ff0000")
        ImageDraw.Draw(coloured).ellipse((0, 0, 20, 20), fill="#00ff00")
        for picture in (self.icon(inside="#203040"), self.icon(inside=(0, 0, 0, 0)), coloured, Image.new("RGBA", (96, 96), "black"),
                        Image.new("RGBA", (401, 401), "black")):
            self.assertIsNone(ground.without(picture, (0, 0, 0)))

    def test_tint_on_a_ground_that_is_not_black(self):
        images = {"i": (".png", png(self.icon(inside="#0000ff", ink="#ffffff")))}
        body = part('<Image resource="i"/>', "PartImage", x=100, y=100, width=96, height=96, tintColor="#ffff00")
        files, _ = convert(scene(body, "#ff0000ff"), images=images)
        self.assertTrue(files)


class Previews(unittest.TestCase):
    def test_transparent_parts_stay(self):
        picture = Image.new("RGBA", (450, 450))
        ImageDraw.Draw(picture).rectangle((200, 200, 250, 250), fill="red")
        for data in preview.sizes("x", png(picture)).values():
            p = Image.open(io.BytesIO(data)).convert("RGBA")
            self.assertEqual((p.getpixel((p.width // 2, p.height // 4))[3], p.getpixel((p.width // 2, p.height // 2))[3]), (0, 255))


if __name__ == "__main__":
    unittest.main()
