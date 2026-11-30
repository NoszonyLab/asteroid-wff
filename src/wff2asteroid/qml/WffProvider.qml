// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick

// What a complication shows: a source of the watch in one of the types the face can draw
QtObject {
    id: root

    property string source
    property var data
    property var dayNow
    property var locale
    property var accepted: []
    // The type the face wants for this source
    property string preferredSource
    property string preferredType

    readonly property var types: ({
        "battery": ["RANGED_VALUE", "SHORT_TEXT", "MONOCHROMATIC_IMAGE"],
        "steps": ["GOAL_PROGRESS", "RANGED_VALUE", "SHORT_TEXT", "MONOCHROMATIC_IMAGE"],
        "heart-rate": ["SHORT_TEXT", "MONOCHROMATIC_IMAGE"],
        "notifications": ["SHORT_TEXT", "MONOCHROMATIC_IMAGE"],
        "date": ["SHORT_TEXT", "LONG_TEXT", "MONOCHROMATIC_IMAGE"],
        "weekday": ["SHORT_TEXT", "LONG_TEXT"],
        "feels-like": ["SHORT_TEXT"],
        "temperature": ["SHORT_TEXT"],
        "uv": ["RANGED_VALUE", "SHORT_TEXT"],
        "high": ["SHORT_TEXT"],
        "low": ["SHORT_TEXT"],
        "weather": ["SHORT_TEXT", "LONG_TEXT"]
    })
    readonly property string type: {
        var mine = types[source] || []
        if ((source === "high" || source === "low" || source === "weather") && data.weatherDays <= 0)
            return "EMPTY"
        if (source === "feels-like" && !data.feelsLikeKnown || source === "temperature" && !data.weatherAvailable
                || source === "uv" && data.uv < 0)
            return "EMPTY"
        if (source === preferredSource && mine.indexOf(preferredType) >= 0 && accepted.indexOf(preferredType) >= 0)
            return preferredType
        for (var i = 0; i < accepted.length; i++)
            if (mine.indexOf(accepted[i]) >= 0)
                return accepted[i]
        return "EMPTY"
    }
    readonly property string text: {
        switch (source) {
        case "battery": return data.batteryPercent + "%"
        case "steps": return String(data.steps)
        case "heart-rate": return data.heartRate > 0 ? String(data.heartRate) : "--"
        case "notifications": return String(data.notifications)
        case "date": return String(dayNow.getDate())
        case "weekday": return locale.standaloneDayName(dayNow.getDay(), 1)
        case "feels-like": return data.feelsLike + "°"
        case "temperature": return data.currentTemperature + "°"
        case "uv": return String(Math.round(data.uv))
        case "high": return data.weatherHigh(0) + "°"
        case "low": return data.weatherLow(0) + "°"
        case "weather": return data.weatherName(0)
        }
        return ""
    }
    readonly property string title: source === "date" ? locale.standaloneMonthName(dayNow.getMonth(), 1) : ""
    readonly property real value: source === "battery" ? data.batteryPercent : source === "steps" ? data.steps : source === "uv" ? data.uv : 0
    readonly property real minimum: 0
    readonly property real maximum: source === "steps" ? data.stepGoal : source === "uv" ? 11 : 100
    readonly property string icon: ({ "battery": "battery", "steps": "steps", "heart-rate": "heart",
                                      "notifications": "bell", "date": "calendar", "high": "temperature", "feels-like": "temperature", "temperature": "temperature", "uv": "sun",
                                      "low": "temperature" })[source] || ""
}
