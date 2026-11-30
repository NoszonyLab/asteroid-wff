# SPDX-License-Identifier: GPL-3.0-or-later
"""What of the Watch Face Format is converted. A test compares this with names.json, which is made from the XSD."""
import json
import pathlib

NAMES = json.loads((pathlib.Path(__file__).parent / "names.json").read_text())

CONVERTED, APPROXIMATED, REFUSED, UNUSED = "converted", "approximated", "refused", "unused"

ELEMENTS = {
    "WatchFace": CONVERTED, "Metadata": UNUSED, "Scene": CONVERTED, "Group": CONVERTED,
    "UserConfigurations": CONVERTED, "ListConfiguration": CONVERTED, "ListOption": CONVERTED,
    "BooleanConfiguration": CONVERTED, "BooleanOption": CONVERTED, "ColorConfiguration": CONVERTED,
    "ColorOption": CONVERTED, "Flavors": APPROXIMATED, "Flavor": APPROXIMATED, "Configuration": APPROXIMATED,
    "PhotosConfiguration": (REFUSED, "the phone sends faces no pictures"), "Photos": (REFUSED, "the phone sends faces no pictures"),
    "BitmapFonts": CONVERTED, "BitmapFont": CONVERTED, "Character": CONVERTED, "Word": CONVERTED,
    "PartText": CONVERTED, "Text": CONVERTED, "TextCircular": CONVERTED, "Font": CONVERTED, "Template": CONVERTED,
    "Parameter": CONVERTED, "Upper": CONVERTED, "Lower": CONVERTED, "Underline": CONVERTED, "StrikeThrough": CONVERTED,
    "Shadow": APPROXIMATED, "OutGlow": APPROXIMATED, "Outline": APPROXIMATED, "InlineImage": CONVERTED,
    "PartImage": CONVERTED, "Image": CONVERTED, "ImageFilters": CONVERTED, "HsbFilter": APPROXIMATED,
    "Images": (REFUSED, "pictures that change by themselves or by a tap are not implemented"),
    "PartAnimatedImage": (REFUSED, "animated pictures are not implemented"),
    "AnimatedImage": (REFUSED, "animated pictures are not implemented"),
    "AnimatedImages": (REFUSED, "animated pictures are not implemented"),
    "SequenceImages": (REFUSED, "animated pictures are not implemented"),
    "AnimationController": (REFUSED, "animated pictures are not implemented"),
    "Thumbnail": (REFUSED, "animated pictures are not implemented"),
    "PartDraw": CONVERTED, "Rectangle": CONVERTED, "RoundRectangle": CONVERTED, "Ellipse": CONVERTED, "Line": CONVERTED,
    "Arc": CONVERTED, "Fill": CONVERTED, "Stroke": CONVERTED, "WeightedStroke": CONVERTED, "LinearGradient": CONVERTED,
    "RadialGradient": CONVERTED, "SweepGradient": CONVERTED,
    "AnalogClock": CONVERTED, "HourHand": CONVERTED, "MinuteHand": APPROXIMATED, "SecondHand": CONVERTED,
    "Sweep": CONVERTED, "Tick": APPROXIMATED, "DigitalClock": CONVERTED, "TimeText": CONVERTED,
    "ComplicationSlot": CONVERTED, "Complication": CONVERTED, "DefaultProviderPolicy": CONVERTED,
    "BoundingArc": UNUSED, "BoundingBox": UNUSED, "BoundingOval": UNUSED, "BoundingRoundBox": UNUSED,
    "Condition": CONVERTED, "Expressions": CONVERTED, "Expression": CONVERTED, "Compare": CONVERTED, "Default": CONVERTED,
    "Transform": CONVERTED, "Animation": APPROXIMATED, "Variant": CONVERTED, "Reference": CONVERTED,
    "Gyro": APPROXIMATED, "Launch": (REFUSED, "a tap on a face opens nothing"), "ScreenReader": UNUSED,
    "Localization": (REFUSED, "no time zone or language other than the watch's"),
}

# Attributes that are refused although their element is converted
REFUSED_ATTRIBUTES = {("InlineImage", "source")}


def kind(element):
    entry = ELEMENTS[element]
    return entry if isinstance(entry, str) else entry[0]


def reason(element):
    entry = ELEMENTS.get(element)
    return entry[1] if isinstance(entry, tuple) else "not expected here"


def check(root, report):
    """Names that the format does not have at all"""
    for node in root.walk():
        attributes = NAMES["elements"].get(node.tag)
        if attributes is None:
            report.refused(node.line, f"{node.tag} is no element of the format")
            node.dismiss()
            continue
        for name, value in node.attributes.items():
            if name not in attributes:
                report.refused(node.line, f"{node.tag} {name} is no attribute of the format")
                node.get(name)
            elif attributes[name]:
                # Only truth is taken in any case
                truth = "TRUE" in attributes[name]
                for v in value.split():
                    if (v.upper() if truth else v) not in attributes[name]:
                        report.refused(node.line, f"{node.tag} {name}: {v} is no value of the format")


def complete(root, report):
    """Whatever the converter has passed by without a word"""
    for node in root.walk():
        if not node.visited:
            report.refused(node.line, f"{node.tag} is not converted here")
            node.dismiss()
            continue
        for name in node.unread:
            report.refused(node.line, f"{node.tag} {name} is not converted here")
