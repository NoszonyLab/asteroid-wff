// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtTest
import Watch
import "../src/wff2asteroid/qml" as Face

// Two faces with steps, as the main one and that of the nightstand: one of them is shown
Item {
    id: root

    property var minuteNow: new Date(2026, 10, 30, 12, 0)
    property bool ambient: false
    property bool night: false
    property bool covered: false

    Component {
        id: faceData
        Face.WffData {
            property bool here: true
            live: true
            shown: here && !root.covered
            ambient: root.ambient
            minuteNow: root.minuteNow
            wantSteps: true
            wantHeartRate: true
        }
    }
    Loader { id: main; sourceComponent: faceData; onLoaded: item.here = Qt.binding(function() { return !root.night }) }
    Loader { id: other; sourceComponent: faceData; onLoaded: item.here = Qt.binding(function() { return root.night }) }

    TestCase {
        name: "sensors"
        when: windowShown

        function walk(n) { Watch.steps += n; wait(5) }
        function later(minutes) { root.minuteNow = new Date(root.minuteNow.getTime() + minutes * 60000); wait(5) }

        function init() {
            root.minuteNow = new Date(2026, 10, 30, 12, 0)
            root.night = root.covered = root.ambient = false
            Watch.conf = {}
            Watch.steps = 20000
            main.active = other.active = false
            main.active = other.active = true
            wait(5)
            walk(1)
        }
        function test_on_only_where_it_is_seen() {
            compare(Watch.stepSensors, 1)
            root.covered = true
            wait(5)
            compare([Watch.stepSensors, Watch.heartSensors], [0, 0])
            root.covered = false
            wait(5)
            compare(Watch.stepSensors, 1)
            root.ambient = true
            wait(5)
            compare([Watch.stepSensors, Watch.heartSensors], [0, 0])
            root.ambient = false
            wait(5)
            compare(Watch.stepSensors, 1)
            main.active = other.active = false
            wait(5)
            compare([Watch.stepSensors, Watch.heartSensors], [0, 0])
            // Off, but never destroyed
            compare(Watch.sensorsDestroyed, 0)
        }
        function test_other_faces_do_not_destroy_them() {
            for (var i = 0; i < 5; i++) {
                main.active = false
                wait(5)
                compare(Watch.stepSensors, 0)
                main.active = true
                wait(5)
                compare(Watch.stepSensors, 1)
            }
            compare(Watch.sensorsDestroyed, 0)
            var before = main.item.steps
            walk(10)
            compare(main.item.steps, before + 10)
        }
        function test_steps_while_covered_are_counted_once() {
            var before = main.item.steps
            walk(100)
            compare(main.item.steps, before + 100)
            root.covered = true
            wait(5)
            walk(50)
            later(20)
            root.covered = false
            wait(5)
            compare(main.item.steps, before + 150)
        }
        function test_two_faces_do_not_count_for_each_other() {
            var before = main.item.steps
            walk(100)
            root.night = true
            wait(5)
            compare(other.item.steps, before + 100)
            walk(200)
            later(10)
            compare(other.item.steps, before + 300)
            root.night = false
            wait(5)
            walk(300)
            later(10)
            root.ambient = true
            wait(5)
            later(10)
            root.ambient = false
            wait(5)
            compare(main.item.steps, before + 600)
            root.night = true
            wait(5)
            compare(other.item.steps, before + 600)
        }
        function test_midnight() {
            walk(100)
            root.minuteNow = new Date(2026, 11, 1, 0, 0)
            wait(5)
            walk(7)
            compare(main.item.steps, 7)
        }
        function test_night_with_the_sensor_off() {
            walk(100)
            root.ambient = true
            wait(5)
            root.minuteNow = new Date(2026, 11, 1, 7, 0)
            Watch.steps += 40
            root.ambient = false
            wait(5)
            compare(main.item.steps, 40)
            walk(5)
            compare(main.item.steps, 45)
            root.ambient = true
            wait(5)
            root.minuteNow = new Date(2026, 11, 4, 7, 0)
            Watch.steps += 9000
            root.ambient = false
            wait(5)
            compare(main.item.steps, 0)
        }
        function test_restart_of_the_watch() {
            var before = main.item.steps
            walk(100)
            root.ambient = true
            wait(5)
            Watch.steps = 30
            root.ambient = false
            wait(5)
            compare(main.item.steps, before + 130)
        }
    }
}
