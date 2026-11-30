// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import Nemo.Configuration

// One day of the weather that the phone has sent
Item {
    id: root

    property int day
    readonly property string path: "/org/asteroidos/weather/day" + day + "/"
    readonly property int condition: idValue.value
    readonly property int high: highValue.value
    readonly property int low: lowValue.value

    ConfigurationValue { id: idValue; key: root.path + "id"; defaultValue: 0 }
    ConfigurationValue { id: highValue; key: root.path + "max-temp"; defaultValue: 0 }
    ConfigurationValue { id: lowValue; key: root.path + "min-temp"; defaultValue: 0 }
}
