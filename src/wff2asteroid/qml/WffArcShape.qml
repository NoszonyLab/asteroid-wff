// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import QtQuick.Shapes
import "wff.js" as Wff

// A WffArc as the outline of its stroke, filled
Shape {
    id: root

    property var arc

    preferredRendererType: Shape.CurveRenderer

    ShapePath {
        strokeWidth: -1
        fillRule: ShapePath.WindingFill
        fillColor: root.arc.color
        fillGradient: root.arc.stops > 1 ? sweep : null

        PathSvg {
            path: Wff.arcOutline(root.arc.centerX, root.arc.centerY, root.arc.radius, root.arc.thickness / 2, root.arc.startAngle,
                                 root.arc.degrees, root.arc.cap, root.arc.dashOn, root.arc.dashOff, root.arc.dashPhase)
        }
    }

    // Qt counts counter-clockwise from the right, and takes a whole turn: what is not the gradient has its last colour
    ConicalGradient {
        id: sweep

        readonly property real part: Math.min(1, Math.max(0.001, root.arc.gradientEndAngle - root.arc.gradientStartAngle) / 360)

        function color(i) { return root.arc["c" + Math.max(0, Math.min(i, root.arc.stops - 1))] }
        function at(i) {
            i = Math.max(0, Math.min(i, root.arc.stops - 1))
            var v = i < 4 ? root.arc.at0 : root.arc.at1
            return 1 - part * [v.x, v.y, v.z, v.w][i % 4]
        }
        // Two stops at one place would be one: a little apart, in their order
        function place(i) { return Math.max(0, Math.min(1, at(i) - i * 0.0002)) }

        centerX: root.arc.centerX
        centerY: root.arc.centerY
        angle: 90 - root.arc.gradientStartAngle

        GradientStop { position: 0; color: sweep.color(7) }
        GradientStop { position: sweep.place(7); color: sweep.color(7) }
        GradientStop { position: sweep.place(6); color: sweep.color(6) }
        GradientStop { position: sweep.place(5); color: sweep.color(5) }
        GradientStop { position: sweep.place(4); color: sweep.color(4) }
        GradientStop { position: sweep.place(3); color: sweep.color(3) }
        GradientStop { position: sweep.place(2); color: sweep.color(2) }
        GradientStop { position: sweep.place(1); color: sweep.color(1) }
        GradientStop { position: sweep.place(0); color: sweep.color(0) }
    }
}
