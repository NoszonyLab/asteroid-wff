// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
.pragma library

function pad(n) { return (n < 10 ? "0" : "") + n }
function hour12(d) { return d.getHours() % 12 || 12 }
function isDst(d) { return -d.getTimezoneOffset() > zoneMinutes(d, false) }
function zoneMinutes(d, dst) {
    if (dst)
        return -d.getTimezoneOffset()
    return -Math.max(new Date(d.getFullYear(), 0, 1).getTimezoneOffset(),
                     new Date(d.getFullYear(), 6, 1).getTimezoneOffset())
}
function days(d) { return Math.round(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 86400000) }
function dayOfYear(d) { return days(d) - days(new Date(d.getFullYear(), 0, 1)) + 1 }
function weekInMonth(d, first) {
    var start = (new Date(d.getFullYear(), d.getMonth(), 1).getDay() - first + 7) % 7
    return Math.floor((d.getDate() - 1 + start) / 7) + 1
}
function weekInYear(d) {
    var thursday = days(d) - (d.getDay() + 6) % 7 + 3
    var year = new Date(thursday * 86400000).getUTCFullYear()
    return Math.floor((thursday - Math.round(Date.UTC(year, 0, 1) / 86400000)) / 7) + 1
}
// Days since the new moon of 2000-01-06 18:14 UTC
function moonAge(d) {
    var age = (d.getTime() / 86400000 - 10962.76) % 29.530588
    return age < 0 ? age + 29.530588 : age
}
function moonType(d) { return Math.floor(moonAge(d) / 29.530588 * 8 + 0.5) % 8 }

// A size that a face can have
function bound(v) { return Math.max(-4096, Math.min(4096, v)) || 0 }
function clamp(v, low, high) { return Math.max(low, Math.min(high, v)) }
function round(v) { return Math.round(v) }
function fract(v) { return v - Math.floor(v) }
function sin(v) { return Math.sin(v) }
function cos(v) { return Math.cos(v) }
function tan(v) { return Math.tan(v) }
function asin(v) { return Math.asin(v) }
function acos(v) { return Math.acos(v) }
function atan(v) { return Math.atan(v) }
function log(v) { return Math.log(v) }
function rad(v) { return v * Math.PI / 180 }
function deg(v) { return v * 180 / Math.PI }
function rand(low, high) { return low + Math.random() * (high - low) }
function subText(text, from, to) { return String(text).substring(from, to) }
function textLength(text) { return String(text).length }
function numberFormat(pattern, v) {
    pattern = String(pattern).slice(0, 200)
    var m = /^([^#0,.]*)([#0,]*)(?:\.([#0]*))?(.*)$/.exec(pattern)
    var decimals = m[3] === undefined ? "" : m[3]
    var least = (decimals.match(/0/g) || []).length
    var text = Math.abs(v).toFixed(Math.min(decimals.length, 20))
    var parts = text.split(".")
    var whole = parts[0], rest = parts[1] || ""
    while (rest.length > least && rest.charAt(rest.length - 1) === "0")
        rest = rest.slice(0, -1)
    while (whole.length < (m[2].match(/0/g) || []).length)
        whole = "0" + whole
    if (m[2].indexOf(",") >= 0)
        whole = whole.replace(/\B(?=(\d{3})+$)/g, ",")
    return (v < 0 ? "-" : "") + m[1] + whole + (rest ? "." + rest : "") + m[4]
}
function icuText(pattern, millis) {
    pattern = String(pattern).slice(0, 200)
    return new Date(millis).toLocaleString(Qt.locale(), pattern.replace(/E{4}/g, "dddd").replace(/E+/g, "ddd").replace(/a/g, "AP"))
}
// printf of the Template element
function format(pattern) {
    var args = arguments, next = 1
    return pattern.replace(/%(\d+\$)?([-+0 ,]*)(\d+)?(?:\.(\d+))?([sdfxX%])/g,
                           function(all, position, flags, width, precision, type) {
        if (type === "%")
            return "%"
        // Widths come from the face
        width = Math.min(width || 0, 100)
        if (precision !== undefined)
            precision = Math.min(precision, 20)
        var v = args[position ? parseInt(position) : next++]
        var text
        if (type === "d")
            text = String(Math.trunc(Number(v)))
        else if (type === "f")
            text = Number(v).toFixed(precision === undefined ? 6 : precision)
        else if (type === "s")
            text = v === undefined || v === null ? "" : String(v)
        else
            text = type === "x" ? Math.trunc(v).toString(16) : Math.trunc(v).toString(16).toUpperCase()
        if (flags.indexOf("+") >= 0 && Number(v) >= 0)
            text = "+" + text
        while (width && text.length < width) {
            if (flags.indexOf("-") >= 0)
                text += " "
            else if (flags.indexOf("0") >= 0)
                text = /^[-+]/.test(text) ? text.charAt(0) + "0" + text.slice(1) : "0" + text
            else
                text = " " + text
        }
        return text
    })
}

function colorArgb(a, r, g, b) { return Qt.rgba(r / 255, g / 255, b / 255, a / 255) }
function colorRgb(r, g, b) { return colorArgb(255, r, g, b) }
function list(colors) { return Array.isArray(colors) ? colors : String(colors).trim().split(/\s+/) }
function mix(a, b, t) {
    a = Qt.color(a); b = Qt.color(b)
    return Qt.rgba(a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t, a.b + (b.b - a.b) * t, a.a + (b.a - a.a) * t)
}
function extractColorFromColors(colors, interpolate, value) {
    colors = list(colors)
    value = clamp(value, 0, 1)
    if (!interpolate)
        return Qt.color(colors[Math.min(colors.length - 1, Math.floor(value * colors.length))])
    var at = value * (colors.length - 1), i = Math.min(colors.length - 2, Math.floor(at))
    return colors.length < 2 ? Qt.color(colors[0]) : mix(colors[i], colors[i + 1], at - i)
}
function extractColorFromWeightedColors(colors, weights, interpolate, value) {
    colors = list(colors)
    weights = list(weights).map(Number)
    var total = weights.reduce(function(a, b) { return a + b }, 0)
    var left = clamp(value, 0, 1) * total
    for (var i = 0; i < weights.length; i++) {
        if (left <= weights[i] || i === weights.length - 1)
            return interpolate && i + 1 < colors.length ? mix(colors[i], colors[i + 1], left / weights[i])
                                                        : Qt.color(colors[Math.min(i, colors.length - 1)])
        left -= weights[i]
    }
}

// WEATHER.CONDITION of an OpenWeatherMap id
function condition(id) {
    if (id >= 200 && id < 300) return 9
    if (id === 300 || id === 310 || id === 500 || id === 520) return 12
    if (id >= 300 && id < 400) return 12
    if (id === 511) return 10
    if (id === 502 || id === 503 || id === 504 || id === 522 || id === 531) return 4
    if (id >= 500 && id < 600) return 6
    if (id === 600 || id === 620) return 11
    if (id === 602 || id === 622) return 5
    if (id >= 611 && id <= 616) return 10
    if (id >= 600 && id < 700) return 7
    if (id === 701) return 13
    if (id === 771 || id === 781) return 15
    if (id >= 700 && id < 800) return 3
    if (id === 800) return 8
    if (id === 801 || id === 802) return 14
    if (id === 803 || id === 804) return 2
    return 0
}
var conditionNames = ["Unknown", "Clear", "Cloudy", "Fog", "Heavy rain", "Heavy snow", "Rain", "Snow", "Sunny",
                      "Thunderstorm", "Sleet", "Light snow", "Light rain", "Mist", "Partly cloudy", "Windy"]

// A string resource in the language of the watch
function translate(strings, name, language) {
    var found = strings[name]
    if (!found)
        return name
    var parts = language.split("_")
    return found[parts.join("_")] || found[parts[0]] || found[""]
}

// The outline of a stroked arc as an SVG path. Angles in degrees, clockwise from the top.
function arcOutline(cx, cy, r, half, start, sweep, cap, on, off, phase) {
    var inner = Math.max(0, r - half), outer = r + half

    function point(radius, angle) {
        var a = angle * Math.PI / 180
        return (cx + radius * Math.sin(a)).toFixed(3) + " " + (cy - radius * Math.cos(a)).toFixed(3)
    }
    function arc(radius, angle, large, clockwise) {
        return "A" + radius + " " + radius + " 0 " + (large ? 1 : 0) + " " + (clockwise ? 1 : 0) + " " + point(radius, angle)
    }
    function ring() {
        return "M" + point(outer, 0) + arc(outer, 180, false, true) + arc(outer, 360, false, true) + "Z"
                + (inner > 0 ? "M" + point(inner, 0) + arc(inner, 180, false, false) + arc(inner, 0, false, false) + "Z" : "")
    }
    function piece(from, length) {
        // As long as the circle with its caps: no gap is left
        if (cap > 0.5 && length + 2 * half / r * 180 / Math.PI >= 360 && cap !== 1 || length > 359.99)
            return ring()
        if (cap > 1.5) {
            from -= half / r * 180 / Math.PI
            length += 2 * half / r * 180 / Math.PI
        }
        var end = from + length, large = length > 180
        return "M" + point(outer, from) + arc(outer, end, large, true)
                + (cap === 1 ? "A" + half + " " + half + " 0 0 1 " : "L") + point(inner, end) + arc(inner, from, large, false)
                + (cap === 1 ? "A" + half + " " + half + " 0 0 1 " + point(outer, from) : "") + "Z"
    }

    if (!(r > 0 && half > 0 && sweep > 0))
        return ""
    if (off > 0 && on + off > 0.5) {
        var path = "", total = sweep * Math.PI / 180 * r, unit = 180 / Math.PI / r
        var period = on + off
        for (var s = -((phase % period + period) % period), n = 0; s < total && n < 1000; s += on + off, n++) {
            var a = Math.max(0, s), b = Math.min(total, s + on)
            if (b > a || (b === a && cap > 0))
                path += piece(start + a * unit, (b - a) * unit)
        }
        return path
    }
    return piece(start, sweep)
}
