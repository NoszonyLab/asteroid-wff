// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick

// Text on a circle. Angles are in degrees, clockwise from the top.
Item {
    id: root

    property string text
    readonly property string shown: text.slice(0, 200)
    property real centerX
    property real centerY
    property real radius
    property real startAngle
    property real endAngle
    property bool clockwise: true
    property int align: Text.AlignHCenter
    property font font
    property color color: "white"
    readonly property real perUnit: 180 / Math.PI / Math.max(1, radius)
    readonly property real span: clockwise ? endAngle - startAngle : startAngle - endAngle
    readonly property var places: {
        var out = [], total = 0
        for (var i = 0; i < shown.length; i++) {
            var w = metrics.advanceWidth(shown.charAt(i))
            out.push(total + w / 2)
            total += w
        }
        var shift = align === Text.AlignHCenter ? (span / perUnit - total) / 2 : align === Text.AlignRight ? span / perUnit - total : 0
        return out.map(function(v) { return v + shift })
    }

    FontMetrics {
        id: metrics
        font: root.font
    }

    Repeater {
        model: root.shown.length

        Item {
            id: place

            required property int index
            readonly property real angle: root.startAngle + (root.clockwise ? 1 : -1) * root.places[index] * root.perUnit

            x: root.centerX + root.radius * Math.sin(angle * Math.PI / 180)
            y: root.centerY - root.radius * Math.cos(angle * Math.PI / 180)
            rotation: root.clockwise ? angle : angle + 180

            Text {
                anchors.centerIn: parent
                text: root.shown.charAt(place.index)
                font: root.font
                color: root.color
            }
        }
    }
}
