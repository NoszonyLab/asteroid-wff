// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import QtQuick.Effects

// Multiplies what it is the layer effect of with a colour. Without shaders of its own it colours it, which is the
// same for what is white or grey.
Item {
    id: root

    property var source
    property bool shaders
    property color tint: "white"

    Loader {
        anchors.fill: parent
        sourceComponent: root.shaders ? multiply : color
    }
    Component {
        id: multiply

        ShaderEffect {
            readonly property var source: root.source
            readonly property color tint: root.tint

            fragmentShader: Qt.resolvedUrl("tint.frag.qsb")
        }
    }
    Component {
        id: color

        MultiEffect {
            source: root.source
            colorization: 1
            colorizationColor: root.tint
            opacity: root.tint.a
        }
    }
}
