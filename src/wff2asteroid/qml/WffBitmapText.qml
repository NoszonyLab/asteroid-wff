// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick

// Text in a bitmap font: glyphs is { "0": [file, width, height, left, top, right, bottom], ... }
Item {
    id: root

    property string text
    property var glyphs: ({})
    property string path
    property real size: 10
    property real letterSpacing: 0
    property int align: Text.AlignHCenter
    property int verticalAlign: Text.AlignVCenter
    readonly property var words: glyphs[text] ? [text] : text.slice(0, 200).split("")

    Row {
        spacing: root.letterSpacing * root.size
        x: root.align === Text.AlignHCenter ? (root.width - width) / 2 : root.align === Text.AlignRight ? root.width - width : 0
        y: root.verticalAlign === Text.AlignVCenter ? (root.height - height) / 2
            : root.verticalAlign === Text.AlignBottom ? root.height - height : 0

        Repeater {
            model: root.words.length

            Item {
                id: cell

                required property int index
                readonly property var glyph: root.glyphs[root.words[index]]
                readonly property real scaling: glyph ? root.size / glyph[2] : 0

                width: glyph ? Math.max(0, glyph[1] + glyph[3] + glyph[5]) * scaling : 0
                height: root.size

                Image {
                    x: cell.glyph ? cell.glyph[3] * cell.scaling : 0
                    y: cell.glyph ? cell.glyph[4] * cell.scaling : 0
                    width: cell.glyph ? cell.glyph[1] * cell.scaling : 0
                    height: cell.glyph ? cell.glyph[2] * cell.scaling : 0
                    source: cell.glyph ? root.path + cell.glyph[0] : ""
                    smooth: true
                    mipmap: cell.scaling < 0.6
                }
            }
        }
    }
}
