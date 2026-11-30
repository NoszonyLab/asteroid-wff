// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
pragma Singleton
import QtQuick
import QtSensors

// The sensors of the face. The launcher has one of it, from the first time on, whatever becomes of the face: a heart
// rate sensor that has had a value must not be destroyed with Qt as AsteroidOS had it (the status is written over the
// private part of the sensor). They are only on while a face asks for them.
Item {
    id: root

    property var users: ({})
    property bool wantSteps: false
    property bool wantHeartRate: false

    // The counter, as it was read last
    property int steps: -1
    signal stepsRead()

    // One reading in ten minutes
    property int bpm: 0
    property real readAt: 0
    property bool due: true

    function use(user, steps, heartRate) {
        var next = Object.assign({}, users)
        if (steps || heartRate)
            next[user] = [steps, heartRate]
        else
            delete next[user]
        users = next
        var all = Object.keys(next)
        wantSteps = all.some(function(u) { return next[u][0] })
        wantHeartRate = all.some(function(u) { return next[u][1] })
        look()
    }
    function look() {
        if (Date.now() - readAt >= 600000)
            due = true
    }
    function rest() {
        readAt = Date.now()
        due = false
    }

    StepCounterSensor {
        active: root.wantSteps
        onReadingChanged: {
            if (!root.wantSteps)
                return
            root.steps = reading.steps
            told.start()
        }
    }
    HrmSensor {
        active: root.wantHeartRate && root.due
        onReadingChanged: {
            if (reading.bpm > 0) {
                root.bpm = reading.bpm
                read.start()
            }
        }
    }
    // When the faces know that the sensor is on
    Timer {
        id: told
        interval: 0
        onTriggered: if (root.wantSteps) root.stepsRead()
    }
    // Not while the sensor is telling it
    Timer {
        id: read
        interval: 0
        onTriggered: root.rest()
    }
    // No contact: not again before the next time
    Timer {
        interval: 30000
        running: root.wantHeartRate && root.due
        onTriggered: root.rest()
    }
    Timer {
        interval: 60000
        repeat: true
        running: root.wantHeartRate && !root.due
        onTriggered: root.look()
    }
}
