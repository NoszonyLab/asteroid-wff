// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import QtSensors

// One reading in ten minutes, while the display is on
Item {
    id: root

    property bool ambient
    property bool shown: true
    property var minuteNow: new Date()
    property int bpm: 0
    property real readAt: 0
    property bool due: true

    onMinuteNowChanged: if (minuteNow.getTime() - readAt >= 600000) due = true

    HrmSensor {
        active: root.due && root.shown && !root.ambient
        onReadingChanged: {
            if (reading.bpm > 0) {
                root.bpm = reading.bpm
                root.readAt = root.minuteNow.getTime()
                Qt.callLater(function() { root.due = false })
            }
        }
    }

    // No contact: not again before the next time
    Timer {
        interval: 30000
        running: root.due && root.shown && !root.ambient
        onTriggered: {
            root.readAt = root.minuteNow.getTime()
            root.due = false
        }
    }
}
