// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtTest
import "../src/wff2asteroid/qml/wff.js" as Wff

TestCase {
    name: "wff"

    function test_format() {
        compare(Wff.format("%s°", -4), "-4°")
        compare(Wff.format("%02d:%02d", 7, 5), "07:05")
        compare(Wff.format("%.1f %%", 12.345), "12.3 %")
        compare(Wff.format("%2$s %1$s", "a", "b"), "b a")
        compare(Wff.format("%5d|%-5d|%+d", 42, 42, 42), "   42|42   |+42")
        compare(Wff.format("%05d", -42), "-0042")
        compare(Wff.format("%x %X", 255, 255), "ff FF")
        compare(Wff.format("%d", 3.9), "3")
        compare(Wff.format("%s"), "")
        compare(Wff.format("%99999999d", 1).length, 100)
        compare(Wff.format("%.999f", 1), "1." + "0".repeat(20))
    }
    function test_numberFormat() {
        compare(Wff.numberFormat("#,###", 1234567), "1,234,567")
        compare(Wff.numberFormat("00.0#", 3.14159), "03.14")
        compare(Wff.numberFormat("0.00", -2.5), "-2.50")
        compare(Wff.numberFormat("#", 12.4), "12")
    }
    function test_math() {
        compare(Wff.clamp(5, 0, 1), 1)
        compare(Wff.fract(1.25), 0.25)
        fuzzyCompare(Wff.deg(Math.PI), 180, 1e-9)
        compare(Wff.subText("abcdef", 1, 3), "bc")
        compare(Wff.textLength("abc"), 3)
        var r = Wff.rand(2, 3)
        verify(r >= 2 && r <= 3)
        compare(Wff.bound(1e30), 4096)
        compare(Wff.bound(0 / 0), 0)
        verify(isNaN(Wff.clamp(0 / 0, 0, 1)))
    }
    function test_calendar() {
        compare(Wff.dayOfYear(new Date(2026, 0, 1)), 1)
        compare(Wff.dayOfYear(new Date(2024, 11, 31)), 366)
        compare(Wff.weekInYear(new Date(2027, 0, 1)), 53)
        compare(Wff.weekInYear(new Date(2026, 0, 1)), 1)
        compare(Wff.weekInYear(new Date(2026, 10, 30)), 49)
        compare(Wff.weekInMonth(new Date(2026, 10, 1), 1), 1)
        compare(Wff.weekInMonth(new Date(2026, 10, 30), 1), 6)
        compare(Wff.hour12(new Date(2026, 0, 1, 0, 5)), 12)
        compare(Wff.hour12(new Date(2026, 0, 1, 13)), 1)
        // Full on 2026-11-24, new on 2026-12-09
        compare(Wff.moonType(new Date(2026, 10, 24, 15)), 4)
        compare(Wff.moonType(new Date(2026, 11, 9, 1)), 0)
    }
    function test_zone() {
        // The tests run in Europe/Warsaw
        compare(Wff.zoneMinutes(new Date(2026, 6, 1), false), 60)
        compare(Wff.zoneMinutes(new Date(2026, 6, 1), true), 120)
        verify(Wff.isDst(new Date(2026, 6, 1)))
        verify(!Wff.isDst(new Date(2026, 0, 1)))
    }
    function test_colors() {
        verify(Qt.colorEqual(Wff.colorRgb(255, 0, 0), "#ff0000"))
        verify(Qt.colorEqual(Wff.extractColorFromColors("#ff0000 #00ff00", false, 0.6), "#00ff00"))
        verify(Qt.colorEqual(Wff.extractColorFromColors(["#000000", "#ffffff"], true, 0.2), "#333333"))
        verify(Qt.colorEqual(Wff.extractColorFromColors(["#000000", "#ffffff"], true, 1), "#ffffff"))
        verify(Qt.colorEqual(Wff.extractColorFromWeightedColors("#ff0000 #00ff00", "1 3", false, 0.5), "#00ff00"))
        verify(Qt.colorEqual(Wff.extractColorFromWeightedColors("#ff0000 #00ff00", "1 3", false, 0.2), "#ff0000"))
    }
    function test_condition() {
        // Every id that OpenWeatherMap has
        var ids = [200, 201, 202, 210, 211, 212, 221, 230, 231, 232, 300, 301, 302, 310, 311, 312, 313, 314, 321, 500, 501, 502, 503,
                   504, 511, 520, 521, 522, 531, 600, 601, 602, 611, 612, 613, 615, 616, 620, 621, 622, 701, 711, 721, 731, 741, 751,
                   761, 762, 771, 781, 800, 801, 802, 803, 804]
        for (var i = 0; i < ids.length; i++)
            verify(Wff.condition(ids[i]) > 0, ids[i])
        compare(Wff.condition(0), 0)
        compare(Wff.conditionNames.length, 16)
    }
    function test_translate() {
        var strings = { "a": { "": "Hello", "pl": "Cześć", "en_GB": "Hullo" } }
        compare(Wff.translate(strings, "a", "pl_PL"), "Cześć")
        compare(Wff.translate(strings, "a", "en_GB"), "Hullo")
        compare(Wff.translate(strings, "a", "de_DE"), "Hello")
        compare(Wff.translate(strings, "b", "de_DE"), "b")
    }
}
