// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick

// Pieces of text one after another on one baseline
Item {
    id: root

    default property alias pieces: row.data
    property int align: Text.AlignHCenter
    property int verticalAlign: Text.AlignVCenter

    Row {
        id: row

        readonly property real ascent: {
            var most = 0
            for (var i = 0; i < children.length; i++)
                most = Math.max(most, children[i].baselineOffset)
            return most
        }

        x: root.align === Text.AlignHCenter ? (root.width - width) / 2 : root.align === Text.AlignRight ? root.width - width : 0
        y: root.verticalAlign === Text.AlignVCenter ? (root.height - height) / 2
            : root.verticalAlign === Text.AlignBottom ? root.height - height : 0
    }
}
