// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import Nemo.Configuration

// The weather now, or at one of the steps of three hours, as the phone has sent it. What is missing is -1.
Item {
    id: root

    property string name
    readonly property string path: "/org/asteroidos/weather/" + name + "/"
    readonly property int time: timeValue.value
    readonly property int condition: idValue.value
    readonly property int isDay: dayValue.value
    readonly property int temperature: temperatureValue.value
    readonly property int feelsLike: feelsLikeValue.value
    readonly property bool whole: time > 0 && condition > 0 && temperature > 0

    ConfigurationValue { id: timeValue; key: root.path + "timestamp"; defaultValue: -1 }
    ConfigurationValue { id: idValue; key: root.path + "id"; defaultValue: -1 }
    ConfigurationValue { id: dayValue; key: root.path + "is-day"; defaultValue: -1 }
    ConfigurationValue { id: temperatureValue; key: root.path + "temp"; defaultValue: -1 }
    ConfigurationValue { id: feelsLikeValue; key: root.path + "feels-like"; defaultValue: -1 }
}
