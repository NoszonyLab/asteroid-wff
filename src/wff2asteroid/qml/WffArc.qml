// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick

// The stroke of a part of a circle. Angles are in degrees, clockwise from the top.
// With shaders a change of them changes one number and no geometry; without, it is a Shape.
Item {
    id: root

    property bool shaders
    // Of the screen, in the units of the item
    property real pixel: 1
    property real centerX: 0
    property real centerY: 0
    property real startAngle: 0
    property real endAngle: 0
    property real thickness: 1
    property real radius: 0
    property color color: "white"
    property real cap: 0
    property real dashOn: 0
    property real dashOff: 0
    property real dashPhase: 0
    property real gradientStartAngle: 0
    property real gradientEndAngle: 360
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

    readonly property real degrees: Math.min(360, Math.max(0, endAngle - startAngle)) || 0
    readonly property vector4d ring: Qt.vector4d(radius, thickness / 2, startAngle * Math.PI / 180, degrees * Math.PI / 180)
    readonly property vector4d pattern: Qt.vector4d(cap, dashOn, dashOff, dashPhase)
    readonly property vector4d place: Qt.vector4d(width, height, centerX, centerY)
    readonly property vector4d turn: Qt.vector4d(stops, gradientStartAngle * Math.PI / 180,
                                                 Math.max(0.001, gradientEndAngle - gradientStartAngle) * Math.PI / 180, 0)

    visible: degrees > 0

    Loader {
        anchors.fill: parent
        sourceComponent: !root.shaders ? shape : root.stops > 1 ? gradient : plain
    }
    Component {
        id: plain

        ShaderEffect {
            readonly property real pixel: root.pixel
            readonly property vector4d ring: root.ring
            readonly property vector4d pattern: root.pattern
            readonly property vector4d place: root.place
            readonly property color color: root.color

            fragmentShader: Qt.resolvedUrl("arc.frag.qsb")
        }
    }
    Component {
        id: gradient

        ShaderEffect {
            readonly property real pixel: root.pixel
            readonly property vector4d ring: root.ring
            readonly property vector4d pattern: root.pattern
            readonly property vector4d place: root.place
            readonly property vector4d turn: root.turn
            readonly property color c0: root.c0
            readonly property color c1: root.c1
            readonly property color c2: root.c2
            readonly property color c3: root.c3
            readonly property color c4: root.c4
            readonly property color c5: root.c5
            readonly property color c6: root.c6
            readonly property color c7: root.c7
            readonly property vector4d at0: root.at0
            readonly property vector4d at1: root.at1

            fragmentShader: Qt.resolvedUrl("arc-gradient.frag.qsb")
        }
    }
    Component {
        id: shape

        WffArcShape { arc: root }
    }
}
