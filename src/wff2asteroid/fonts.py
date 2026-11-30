# SPDX-License-Identifier: GPL-3.0-or-later
"""Fonts of a face: may they go along, which characters of them, under which name."""
import io

from fontTools import subset
from fontTools.ttLib import TTFont

from .report import ConversionError

FREE = ("open font license", "openfontlicense", "scripts.sil.org/ofl", "apache license", "apache.org/licenses",
        "creativecommons.org/publicdomain", "bitstream vera", "ubuntu font licen")


def licence(font):
    names = font["name"]
    return " ".join(str(n) for i in (0, 13, 14) for n in [names.getDebugName(i) or ""]).strip()


def is_free(data):
    try:
        text = licence(TTFont(io.BytesIO(data), lazy=True)).lower()
    except Exception as e:     # whatever a damaged font makes of fontTools
        raise ConversionError(f"a font is damaged: {e}") from None
    return any(f in text for f in FREE)


def convert(data, family, characters):
    """A copy of the font under another family name, with these characters or, for None, all of them."""
    try:
        font = TTFont(io.BytesIO(data))
    except Exception as e:
        raise ConversionError(f"font {family}: {e}") from None
    try:
        return renamed(font, family, characters)
    except Exception as e:
        raise ConversionError(f"font {family}: {e}") from None


def renamed(font, family, characters):
    if characters is not None:
        options = subset.Options()
        options.name_IDs = ["*"]
        options.name_languages = ["*"]
        options.notdef_outline = True
        options.layout_features = ["kern", "mark", "mkmk", "ccmp", "locl", "liga"]
        options.hinting = False
        subsetter = subset.Subsetter(options)
        subsetter.populate(text="".join(sorted(characters)))
        subsetter.subset(font)
    names = font["name"]
    for record in list(names.names):
        if record.nameID in (1, 3, 4, 6, 16, 17, 21, 22, 25):
            names.removeNames(record.nameID)
    postscript = "".join(c for c in family if c.isalnum())
    for name_id, text in ((1, family), (2, "Regular"), (3, family), (4, family), (6, postscript)):
        names.setName(text, name_id, 3, 1, 0x409)
    # One file, one family: Qt shall not look for a nearer weight or make one up
    font["OS/2"].usWeightClass = 400
    font["OS/2"].fsSelection = font["OS/2"].fsSelection & ~0b100001 | 0b1000000
    font["head"].macStyle = 0
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()
