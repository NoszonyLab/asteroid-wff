#!/usr/bin/env python3
"""Generate src/wff2asteroid/names.json from the XSD of the Watch Face Format.

Usage: gen-names.py <checkout of github.com/google/watchface>

For every element: its attributes with their enumerated values, over all versions
of the format. Also the data sources and the functions of expressions.
"""
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

XS = "{http://www.w3.org/2001/XMLSchema}"
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "src/wff2asteroid/names.json"


class Version:
    def __init__(self, directory):
        self.groups, self.types, self.global_attributes, self.roots = {}, {}, {}, []
        for path in sorted(directory.rglob("*.xsd")):
            root = ET.parse(path).getroot()
            self.roots.append(root)
            for node in root:
                name = node.get("name")
                if node.tag == XS + "attributeGroup":
                    self.groups[name] = node
                elif node.tag in (XS + "complexType", XS + "simpleType"):
                    self.types[name] = node
                elif node.tag == XS + "attribute":
                    self.global_attributes[name] = node

    def values(self, node):
        """Enumerated values of an attribute or type, empty if it takes others too."""
        if node is None:
            return []
        if node.tag == XS + "attribute":
            inner = node.find(XS + "simpleType")
            return self.values(inner if inner is not None else self.types.get(node.get("type")))
        union = node.find(XS + "union")
        if union is not None:
            found = []
            for member in union.get("memberTypes", "").split():
                values = self.values(self.types.get(member))
                if not values:
                    return []
                found += values
            return found
        listed = node.find(XS + "list")
        if listed is not None:
            return self.values(self.types.get(listed.get("itemType")))
        restriction = node.find(XS + "restriction")
        if restriction is None:
            return []
        return [e.get("value") for e in restriction.findall(XS + "enumeration")]

    def attributes(self, node, out):
        """Attributes declared at node, not those of elements nested in it."""
        for child in node:
            if child.tag == XS + "element":
                continue
            if child.tag == XS + "attribute":
                target = child
                if child.get("ref"):
                    target = self.global_attributes[child.get("ref")]
                out.setdefault(target.get("name"), set()).update(self.values(target))
            elif child.tag == XS + "attributeGroup":
                self.attributes(self.groups[child.get("ref")], out)
            else:
                if child.tag == XS + "extension" and child.get("base") in self.types:
                    self.attributes(self.types[child.get("base")], out)
                self.attributes(child, out)

    def elements(self):
        for root in self.roots:
            for node in root.iter(XS + "element"):
                name = node.get("name")
                if not name:
                    continue
                attributes = {}
                if node.get("type") in self.types:
                    self.attributes(self.types[node.get("type")], attributes)
                self.attributes(node, attributes)
                yield name, attributes, node.get("abstract") == "true"

    def names(self, type_name, pattern):
        found = set()
        node = self.types.get(type_name)
        if node is None:
            return found
        for child in node.iter():
            if child.tag in (XS + "enumeration", XS + "pattern"):
                match = re.fullmatch(pattern, child.get("value"))
                if match:
                    found.add(match.group(1).replace(r"\.\d+\.", ".n.").replace("\\", ""))
        return found


def main():
    documents = pathlib.Path(sys.argv[1]) / "third_party/wff/specification/documents"
    elements, sources, functions = {}, set(), set()
    versions = sorted(p.name for p in documents.iterdir() if p.is_dir())
    for version in versions:
        v = Version(documents / version)
        for name, attributes, abstract in v.elements():
            if abstract:
                continue
            entry = elements.setdefault(name, {})
            for attribute, values in attributes.items():
                entry.setdefault(attribute, set()).update(values)
        for type_name in v.types:
            if "source" in type_name.lower() and "colorlist" not in type_name.lower():
                sources |= v.names(type_name, r"([A-Z][A-Z0-9_.\\dn+]*)")
        functions |= v.names("_functionType", r"(\w+)\(.*\)")
    OUT.write_text(json.dumps({
        "versions": versions,
        "elements": {k: {a: sorted(x) for a, x in sorted(v.items())} for k, v in sorted(elements.items())},
        "sources": sorted(sources),
        "functions": sorted(functions),
    }, indent=1) + "\n")


main()
