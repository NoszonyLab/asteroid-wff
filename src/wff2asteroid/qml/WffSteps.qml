// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import Nemo.Configuration
import "wff.js" as Wff

// Steps of today from a counter that runs since the start of the watch. It is read in ambient mode only for a face
// that shows steps there.
Item {
    id: root

    property var sensors
    property bool counting
    property var minuteNow: new Date()
    property int raw: -1
    // Of the reading: what was counted before midnight is not of the new day
    property int rawDay: -1
    readonly property int day: Wff.days(minuteNow)
    readonly property bool sameDay: storedDay.value === day
    readonly property int passed: raw < 0 || storedDay.value < 0 ? 0 : raw >= storedRaw.value ? raw - storedRaw.value : raw
    // Since the last stored value, if that is of today or of this run of the face: what was counted
    // before it on another day is not of today
    property bool following: false
    readonly property int today: sameDay ? storedTotal.value + passed : following && day - storedDay.value === 1 && rawDay === day ? passed : 0

    function store() {
        if (raw < 0)
            return
        var total = today
        storedRaw.value = raw
        storedTotal.value = total
        storedDay.value = day
        following = true
    }

    Connections {
        target: root.sensors
        enabled: root.counting
        function onStepsRead() {
            root.rawDay = root.day
            root.raw = root.sensors.steps
        }
    }
    // Later, because what is stored is what today depends on. A Timer goes with the face; Qt.callLater() would call
    // into one that is being destroyed.
    Timer {
        id: later
        interval: 0
        onTriggered: {
            root.store()
            // The sensor is off: from now on another face may be the one that counts
            if (!root.counting)
                root.raw = -1
        }
    }
    onDayChanged: later.start()
    onCountingChanged: if (!counting) later.start()
    // For a watch without an ambient mode, or one that stops all at once
    onMinuteNowChanged: if (minuteNow.getMinutes() % 10 === 0) later.start()
    onRawChanged: if (!sameDay || !following) later.start()
    Component.onDestruction: store()

    ConfigurationValue { id: storedDay; key: "/org/asteroidos/wff2asteroid/steps/day"; defaultValue: -1 }
    ConfigurationValue { id: storedRaw; key: "/org/asteroidos/wff2asteroid/steps/counter"; defaultValue: -1 }
    ConfigurationValue { id: storedTotal; key: "/org/asteroidos/wff2asteroid/steps/total"; defaultValue: 0 }
}
