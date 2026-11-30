// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick

// Multiplies what it is the layer effect of with a colour
ShaderEffect {
    property var source
    property color tint: "white"

    fragmentShader: Qt.resolvedUrl("tint.frag.qsb")
}
