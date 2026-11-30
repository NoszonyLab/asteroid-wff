// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import Nemo.Configuration
import Nemo.Mce
import "wff.js" as Wff

// What the watch knows. Nothing here polls; sensors run only where the face asks for them.
Item {
    id: root

    // The face on the screen of the launcher, not its preview or the settings
    property bool live
    property bool ambient
    // Not covered by anything. Sensors are off then, but they stay: they are not made anew with every app
    property bool shown: true
    property var minuteNow
    property bool wantSteps
    property bool stepsInAmbient
    property bool wantHeartRate
    property bool wantNotifications
    property int stepGoal: 10000

    readonly property int batteryPercent: battery.percent
    readonly property bool batteryCharging: batteryState.value === MceBatteryState.Charging
    readonly property int steps: stepsLoader.item ? stepsLoader.item.today : 0
    readonly property int heartRate: heartRateLoader.item ? heartRateLoader.item.bpm : 0
    readonly property int notifications: notificationsLoader.item ? notificationsLoader.item.count : 0

    readonly property bool fahrenheit: useFahrenheit.value === true
    readonly property int weatherTime: timestamp.value
    // Days that have passed since the phone sent the weather
    readonly property int weatherAge: Wff.days(minuteNow) - Wff.days(new Date(weatherTime * 1000))
    readonly property int weatherDays: {
        var seconds = minuteNow.getTime() / 1000 - weatherTime
        return weatherTime > 0 && seconds < 86400 && weatherAge >= 0 ? 5 - weatherAge : 0
    }
    readonly property bool weatherIsDay: minuteNow.getHours() >= 6 && minuteNow.getHours() < 18

    readonly property var forecast: [day0, day1, day2, day3, day4]

    function weatherDay(n) { return forecast[Math.max(0, Math.min(4, n + weatherAge))] }
    function weatherCondition(n) { return Wff.condition(weatherDay(n).condition) }
    function weatherName(n) { return Wff.conditionNames[weatherCondition(n)] }
    function weatherHigh(n) { return degrees(weatherDay(n).high) }
    function weatherLow(n) { return degrees(weatherDay(n).low) }
    function degrees(kelvin) { return Math.round(fahrenheit ? (kelvin - 273) * 9 / 5 + 32 : kelvin - 273) }

    MceBatteryLevel { id: battery }
    MceBatteryState { id: batteryState }

    ConfigurationValue {
        id: useFahrenheit
        key: "/org/asteroidos/settings/use-fahrenheit"
        defaultValue: false
    }
    ConfigurationValue {
        id: timestamp
        key: "/org/asteroidos/weather/timestamp-day0"
        defaultValue: 0
    }
    WffWeatherDay { id: day0; day: 0 }
    WffWeatherDay { id: day1; day: 1 }
    WffWeatherDay { id: day2; day: 2 }
    WffWeatherDay { id: day3; day: 3 }
    WffWeatherDay { id: day4; day: 4 }

    // In files of their own, because not every image and not every process has these modules
    Loader {
        id: stepsLoader
        active: root.live && root.wantSteps
        source: "WffSteps.qml"
        onLoaded: {
            item.shown = Qt.binding(function() { return root.shown })
            item.inAmbient = Qt.binding(function() { return root.stepsInAmbient })
            item.ambient = Qt.binding(function() { return root.ambient })
            item.minuteNow = Qt.binding(function() { return root.minuteNow })
        }
    }
    Loader {
        id: heartRateLoader
        active: root.live && root.wantHeartRate
        source: "WffHeartRate.qml"
        onLoaded: {
            item.shown = Qt.binding(function() { return root.shown })
            item.ambient = Qt.binding(function() { return root.ambient })
            item.minuteNow = Qt.binding(function() { return root.minuteNow })
        }
    }
    Loader {
        id: notificationsLoader
        active: root.live && root.wantNotifications
        source: "WffNotifications.qml"
    }
}
