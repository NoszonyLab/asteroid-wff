// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import QtQuick.Shapes
import "wff.js" as Wff

// The stroke of a part of a circle, as its outline, filled. Angles are in degrees, clockwise from the top.
// No ShaderEffect and no grab: the launcher has crashed with a face that had them.
Shape {
    id: root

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

    readonly property real degrees: Math.min(360, Math.max(0, endAngle - startAngle)) || 0
    // Of WffArcGradient
    property ShapeGradient gradient: null

    visible: degrees > 0
    preferredRendererType: Shape.CurveRenderer

    ShapePath {
        strokeWidth: -1
        fillRule: ShapePath.WindingFill
        fillColor: root.color
        fillGradient: root.gradient

        PathSvg {
            path: Wff.arcOutline(root.centerX, root.centerY, root.radius, root.thickness / 2, root.startAngle, root.degrees,
                                 root.cap, root.dashOn, root.dashOff, root.dashPhase)
        }
    }
}
