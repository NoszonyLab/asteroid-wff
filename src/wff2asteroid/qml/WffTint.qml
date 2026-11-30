// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import QtQuick.Effects

// Colours what it is the layer effect of: the same as a multiplication for what is white or grey.
// The opacity of a layer effect is that of its item, so the one of the colour is inside.
Item {
    id: root

    property var source
    property color tint: "white"

    MultiEffect {
        anchors.fill: parent
        source: root.source
        colorization: 1
        colorizationColor: Qt.rgba(root.tint.r, root.tint.g, root.tint.b, 1)
        opacity: root.tint.a
    }
}
