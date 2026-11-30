// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtTest
import Watch
import "../src/wff2asteroid/qml" as Face

Item {
    id: root

    property var minuteNow: new Date(2026, 10, 30, 12, 0)
    readonly property int t: minuteNow.getTime() / 1000

    Face.WffData { id: data; minuteNow: root.minuteNow }
    Face.WffProvider { id: feels; source: "feels-like"; data: data; accepted: ["SHORT_TEXT"]; dayNow: root.minuteNow; locale: Qt.locale() }
    Face.WffProvider { id: uv; source: "uv"; data: data; accepted: ["RANGED_VALUE", "SHORT_TEXT"]; dayNow: root.minuteNow; locale: Qt.locale() }

    TestCase {
        name: "weather"

        function put(where, values) {
            var next = Object.assign({}, Watch.conf)
            for (var k in values)
                next["/org/asteroidos/weather/" + where + "/" + k] = values[k]
            Watch.conf = next
        }
        function now(values) {
            put("now", Object.assign({ "timestamp": root.t - 600, "id": 500, "is-day": 1, "temp": 2851, "feels-like": 2811, "uv": -1 }, values || {}))
        }
        function step(i, at, values) {
            put("hour" + i, Object.assign({ "timestamp": at, "id": 800, "is-day": 1, "temp": 2931, "feels-like": 2921 }, values || {}))
        }
        function init() {
            Watch.conf = {}
            data.hourWidth = 1
        }

        function test_nothing() {
            verify(!data.weatherAvailable)
            compare([data.currentCondition, data.currentTemperature, data.hourAvailable(1), data.uv], [0, 0, false, -1])
            compare([feels.type, uv.type], ["EMPTY", "EMPTY"])
        }
        function test_now() {
            now()
            verify(data.weatherAvailable)
            compare([data.currentCondition, data.currentTemperature, data.weatherIsDay], [12, 12, true])
            compare([feels.type, feels.text], ["SHORT_TEXT", "8°"])
            compare(uv.type, "EMPTY")
            now({ "uv": 52 })
            compare([uv.type, uv.value, uv.maximum, uv.text], ["RANGED_VALUE", 5.2, 11, "5"])
        }
        function test_fahrenheit() {
            now({ "temp": 2711, "feels-like": 2691 })
            Watch.set("/org/asteroidos/settings/use-fahrenheit", true)
            // -2.05 and -4.05 degrees Celsius
            compare([data.currentTemperature, data.feelsLike], [28, 25])
        }
        function test_age() {
            for (var c of [[-10799, true], [-10801, false], [0, true], [590, true], [610, false], [86400 * 400, false]]) {
                now({ "timestamp": root.t + c[0] })
                compare(data.weatherNow, c[1], c[0])
            }
        }
        function test_missing() {
            now({ "feels-like": -1 })
            compare([data.currentTemperature, feels.type], [12, "EMPTY"])
            now({ "is-day": -1 })
            compare(data.weatherIsDay, true)
            now({ "is-day": 0 })
            compare(data.weatherIsDay, false)
            for (var key of ["id", "temp", "timestamp"]) {
                var lost = {}
                lost[key] = -1
                now(lost)
                compare(data.weatherNow, false, key)
            }
        }
        function test_days_are_the_rest() {
            put("day0", { "id": 800, "max-temp": 285, "min-temp": 275 })
            Watch.set("/org/asteroidos/weather/timestamp-day0", root.t - 3600)
            verify(data.weatherAvailable && !data.weatherNow)
            compare([data.currentCondition, data.currentTemperature], [8, 12])
            now()
            compare([data.currentCondition, data.currentTemperature], [12, 12])
        }
        function test_steps() {
            // 10 to 13, 13 to 16, 16 to 19 o'clock, in no order
            step(2, root.t - 7200, { "temp": 2731 + 10 })
            step(0, root.t + 3600, { "temp": 2731 + 50, "id": 500 })
            step(1, root.t + 3600 + 10800, { "temp": 2731 + 90, "is-day": 0 })
            compare([1, 2, 3, 4, 5, 6].map(data.hourTemperature), [5, 5, 5, 9, 9, 9])
            compare(data.hourTemperature(0), 1)
            compare([data.hourCondition(1), data.hourCondition(4)], [12, 8])
            compare([data.hourIsDay(1), data.hourIsDay(4)], [true, false])
            compare([data.hourAvailable(6), data.hourAvailable(7)], [true, false])
            data.hourWidth = 3
            compare([1, 2, 3].map(data.hourTemperature), [5, 9, 0])
        }
        function test_steps_that_are_not_there() {
            step(0, root.t, { "id": -1, "is-day": -1, "temp": -1, "feels-like": -1 })
            compare(data.hourAvailable(1), false)
            step(0, -1)
            compare(data.hourAvailable(1), false)
            // Twice while they are being sent
            step(0, root.t)
            step(1, root.t, { "temp": 2831 })
            compare(data.hourTemperature(1), 20)
            // A clock that is wrong
            Watch.conf = {}
            step(0, root.t + 86400 * 30)
            compare(data.hourAvailable(1), false)
            step(0, root.t, { "is-day": -1 })
            compare([data.hourIsDay(1), data.hourIsDay(8)], [true, false])
        }
        function test_gap() {
            step(0, root.t + 7200)
            compare([1, 2].map(data.hourAvailable), [false, true])
        }
        function test_minutes_pass() {
            step(0, root.t - 10800 + 60)
            step(1, root.t + 60, { "temp": 2831 })
            compare(data.hourTemperature(0), 20)
            root.minuteNow = new Date(root.minuteNow.getTime() + 120000)
            compare(data.hourTemperature(0), 10)
            root.minuteNow = new Date(2026, 10, 30, 12, 0)
        }
    }
}
