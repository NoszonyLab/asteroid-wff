// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import QtSensors
import Nemo.Configuration
import "wff.js" as Wff

// Steps of today from a counter that runs since the start of the watch. The sensor is on in
// ambient mode only for a face that shows steps there.
Item {
    id: root

    property bool ambient
    property bool inAmbient
    property bool shown: true
    property var minuteNow: new Date()
    readonly property bool counting: shown && (!ambient || inAmbient)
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
    // The sensor goes off: from then on another face may be the one that counts
    function leave() {
        store()
        raw = -1
    }

    // Later, because what is stored is what today depends on
    onDayChanged: Qt.callLater(store)
    onCountingChanged: if (!counting) Qt.callLater(leave)
    // For a watch without an ambient mode, or one that stops all at once
    onMinuteNowChanged: if (minuteNow.getMinutes() % 10 === 0) Qt.callLater(store)
    onRawChanged: if (!sameDay || !following) Qt.callLater(store)
    Component.onDestruction: store()

    ConfigurationValue { id: storedDay; key: "/org/asteroidos/wff2asteroid/steps/day"; defaultValue: -1 }
    ConfigurationValue { id: storedRaw; key: "/org/asteroidos/wff2asteroid/steps/counter"; defaultValue: -1 }
    ConfigurationValue { id: storedTotal; key: "/org/asteroidos/wff2asteroid/steps/total"; defaultValue: 0 }

    StepCounterSensor {
        active: root.counting
        onReadingChanged: {
            if (!root.counting)
                return
            root.rawDay = root.day
            root.raw = reading.steps
        }
    }
}
