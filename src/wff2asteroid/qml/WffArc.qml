// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick

// The stroke of a part of a circle. Angles are in degrees, clockwise from the top.
// A change of them changes uniforms only.
ShaderEffect {
    property real centerX: 0
    property real centerY: 0
    property real startAngle: 0
    property real endAngle: 0
    property real thickness: 1
    property real gradientStartAngle: 0
    property real gradientEndAngle: 360
    property color color: "white"

    property real radius: 0
    property real cap: 0
    property real dashOn: 0
    property real dashOff: 0
    property real dashPhase: 0
    property real stops: 0
    property color c0
    property color c1
    property color c2
    property color c3
    property color c4
    property color c5
    property color c6
    property color c7
    property vector4d at0
    property vector4d at1

    readonly property real halfWidth: thickness / 2
    readonly property real start: startAngle * Math.PI / 180
    readonly property real sweep: Math.min(360, Math.max(0, endAngle - startAngle)) * Math.PI / 180
    readonly property real gradientStart: gradientStartAngle * Math.PI / 180
    readonly property real gradientSweep: Math.max(0.001, gradientEndAngle - gradientStartAngle) * Math.PI / 180
    readonly property vector2d size: Qt.vector2d(width, height)
    readonly property vector2d center: Qt.vector2d(centerX, centerY)

    visible: sweep > 0
    fragmentShader: Qt.resolvedUrl("arc.frag.qsb")
}
