// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import Nemo.Configuration

// Whether the shaders work here: the driver links them when they are drawn first, and ShaderEffect.status says nothing
// of that. So they are drawn once, small and behind the face, and looked at.
Item {
    id: root

    property bool active
    readonly property bool passed: result === 1 && !off
    readonly property bool done: result >= 0 || off || tries >= 5
    readonly property bool off: option.value === "off"
    property int result: -1
    property int tries: 0
    property int wrong: 0
    property bool resting: false

    onActiveChanged: if (active) tries = 0

    // Nothing to look at, for example with the display off: that is no answer, so again later
    function again() {
        tries++
        resting = true
    }
    function finish(ok) {
        if (result >= 0 || resting)
            return
        if (!ok && ++wrong < 2)
            return again()
        result = ok ? 1 : 0
        if (!ok)
            console.warn("wff: the shaders do not work here, arcs are shapes")
    }

    width: 48
    height: 16

    // "off" for a look without them
    ConfigurationValue { id: option; key: "/org/asteroidos/wff2asteroid/shaders"; defaultValue: "auto" }

    Timer {
        interval: 2000
        running: root.resting && root.active && !root.done
        onTriggered: root.resting = false
    }
    Loader {
        anchors.fill: parent
        active: root.active && !root.done && !root.resting

        sourceComponent: Item {
            id: test

            function look() {
                if (!samples.grabToImage(function(grabbed) {
                    picture.grabbed = grabbed
                    picture.source = grabbed.url
                }))
                    root.again()
            }
            function judge() {
                var context = canvas.getContext("2d")
                if (!context)
                    return root.again()
                // The grab has the pixels of the screen
                context.drawImage(picture, 0, 0, 48, 16)
                var wanted = [[255, 0, 0], [0, 255, 0], [0, 0, 255]]
                for (var i = 0; i < 3; i++) {
                    var found = context.getImageData(16 * i + 5, 8, 1, 1).data
                    for (var j = 0; j < 3; j++)
                        if (Math.abs(found[j] - wanted[i][j]) > 40 || found[3] < 200)
                            return root.finish(false)
                }
                root.finish(true)
            }

            Row {
                id: samples

                WffArc {
                    width: 16
                    height: 16
                    shaders: true
                    centerX: 8
                    centerY: 8
                    radius: 4
                    thickness: 6
                    endAngle: 350
                    color: "#ff0000"
                }
                WffArc {
                    width: 16
                    height: 16
                    shaders: true
                    centerX: 8
                    centerY: 8
                    radius: 4
                    thickness: 6
                    endAngle: 350
                    stops: 2
                    c0: "#00ff00"
                    c1: "#00ff00"
                    at0: Qt.vector4d(0, 1, 1, 1)
                    at1: Qt.vector4d(1, 1, 1, 1)
                }
                Rectangle {
                    width: 16
                    height: 16
                    layer.enabled: true
                    layer.effect: WffTint { shaders: true; tint: "#0000ff" }
                }
            }
            Image {
                id: picture

                // Keeps the picture alive
                property var grabbed
                onStatusChanged: if (status === Image.Ready && canvas.available) test.judge()
            }
            Canvas {
                id: canvas

                width: 48
                height: 16
                renderTarget: Canvas.Image
                renderStrategy: Canvas.Immediate
                onAvailableChanged: if (available && picture.status === Image.Ready) test.judge()
            }
            // After the first frames of the face
            Timer {
                interval: 100
                running: true
                onTriggered: test.look()
            }
            Timer {
                interval: 5000
                running: true
                onTriggered: root.again()
            }
        }
    }
}
