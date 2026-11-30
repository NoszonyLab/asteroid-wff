# SPDX-License-Identifier: GPL-3.0-or-later
"""Previews in the sizes the settings and the phone look for."""
import io

from PIL import Image, ImageChops, ImageDraw, UnidentifiedImageError

from .report import ConversionError

SIZES = (180, 192)
# The phone takes no larger ones
MOST = 59000


def sizes(name, data):
    try:
        picture = Image.open(io.BytesIO(data)).convert("RGBA").resize((450, 450), Image.LANCZOS)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as e:
        raise ConversionError(f"preview: {e}") from None
    mask = Image.new("L", (picture.width * 2, picture.height * 2))
    ImageDraw.Draw(mask).ellipse((0, 0, mask.width - 1, mask.height - 1), fill=255)
    picture.putalpha(ImageChops.multiply(picture.getchannel("A"), mask.resize(picture.size, Image.LANCZOS)))
    # No large one: the settings would leave it behind when they remove the face
    return {f"{size}/{name}.webp": webp(picture.resize((size, size), Image.LANCZOS)) for size in SIZES}


def webp(picture):
    for quality in (90, 75, 50, 25):
        out = io.BytesIO()
        picture.save(out, "WEBP", quality=quality)
        if len(out.getvalue()) <= MOST:
            break
    return out.getvalue()
