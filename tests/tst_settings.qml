// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtTest
import Nemo.Configuration
import Watch
import "../src/wff2asteroid/qml" as Face

Item {
    width: 450
    height: 450

    ConfigurationValue { id: style; key: "/style"; defaultValue: "a" }
    ConfigurationValue { id: slot; key: "/slot"; defaultValue: "" }

    Face.WffSettings {
        id: page
        anchors.fill: parent
        rows: [
            { title: "Style", config: style, options: [{ id: "a", label: "A" }, { id: "b", label: "B" }] },
            { title: "Slot", config: slot, options: [{ id: "", label: "Empty" }, { id: "battery", label: "Battery" }] }
        ]
    }

    TestCase {
        name: "settings"
        when: windowShown

        function test_taps() {
            compare(page.implicitHeight, 2 * 108 + 90)
            mouseClick(page, 225, 50)
            compare(Watch.conf["/style"], "b")
            compare(slot.value, "")
            mouseClick(page, 225, 50)
            compare(style.value, "a")
            mouseClick(page, 225, 160)
            compare(Watch.conf["/slot"], "battery")
        }
        function test_value_from_elsewhere() {
            Watch.set("/style", "b")
            compare(style.value, "b")
            mouseClick(page, 225, 50)
            compare(style.value, "a")
            Watch.set("/style", "gone")
            mouseClick(page, 225, 50)
            compare(style.value, "b")
        }
    }
}
