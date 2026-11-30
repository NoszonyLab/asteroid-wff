# SPDX-License-Identifier: GPL-3.0-or-later
"""Data sources of the Watch Face Format and what AsteroidOS has for them.

A clock source is a property of the face that depends on a tick: `now` changes every
second, `minuteNow` every minute, `dayNow` every day. QML stops at a value that has not
changed, so what a face names decides how often it is evaluated.
"""
import re

SECOND, MINUTE, DAY, LOCALE, DATA = "second", "minute", "day", "locale", "data"

CLOCK = {
    # name: (tick, QML type, JavaScript)
    "MILLISECOND": ("fast", "int", "fastNow.getMilliseconds()"),
    "SECOND_MILLISECOND": ("fast", "real", "fastNow.getSeconds() + fastNow.getMilliseconds() / 1000"),
    "SECOND": (SECOND, "int", "now.getSeconds()"),
    "SECOND_Z": (SECOND, "string", "Wff.pad(now.getSeconds())"),
    "MINUTE_SECOND": (SECOND, "real", "now.getMinutes() + now.getSeconds() / 60"),
    "SECONDS_IN_DAY": (SECOND, "int", "now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds()"),
    "SECONDS_SINCE_EPOCH": (SECOND, "real", "Math.floor(now.getTime() / 1000)"),
    "UTC_TIMESTAMP": (SECOND, "real", "now.getTime()"),
    "MINUTE": (MINUTE, "int", "minuteNow.getMinutes()"),
    "MINUTE_Z": (MINUTE, "string", "Wff.pad(minuteNow.getMinutes())"),
    "MINUTES_SINCE_EPOCH": (MINUTE, "real", "Math.floor(minuteNow.getTime() / 60000)"),
    "HOURS_SINCE_EPOCH": (MINUTE, "real", "Math.floor(minuteNow.getTime() / 3600000)"),
    "HOUR_0_11": (MINUTE, "int", "minuteNow.getHours() % 12"),
    "HOUR_0_11_Z": (MINUTE, "string", "Wff.pad(minuteNow.getHours() % 12)"),
    "HOUR_0_11_MINUTE": (MINUTE, "real", "minuteNow.getHours() % 12 + minuteNow.getMinutes() / 60"),
    "HOUR_1_12": (MINUTE, "int", "Wff.hour12(minuteNow)"),
    "HOUR_1_12_Z": (MINUTE, "string", "Wff.pad(Wff.hour12(minuteNow))"),
    "HOUR_1_12_MINUTE": (MINUTE, "real", "Wff.hour12(minuteNow) + minuteNow.getMinutes() / 60"),
    "HOUR_0_23": (MINUTE, "int", "minuteNow.getHours()"),
    "HOUR_0_23_Z": (MINUTE, "string", "Wff.pad(minuteNow.getHours())"),
    "HOUR_0_23_MINUTE": (MINUTE, "real", "minuteNow.getHours() + minuteNow.getMinutes() / 60"),
    "HOUR_1_24": (MINUTE, "int", "minuteNow.getHours() || 24"),
    "HOUR_1_24_Z": (MINUTE, "string", "Wff.pad(minuteNow.getHours() || 24)"),
    "HOUR_1_24_MINUTE": (MINUTE, "real", "(minuteNow.getHours() || 24) + minuteNow.getMinutes() / 60"),
    "AMPM_STATE": (MINUTE, "int", "minuteNow.getHours() < 12 ? 0 : 1"),
    "AMPM_STRING": (MINUTE, "string", "minuteNow.getHours() < 12 ? locale.amText : locale.pmText"),
    "AMPM_STRING_SHORT": (MINUTE, "string", "minuteNow.getHours() < 12 ? locale.amText : locale.pmText"),
    "AMPM_STRING_ENG": (MINUTE, "string", "minuteNow.getHours() < 12 ? 'AM' : 'PM'"),
    "DAY_HOUR": (MINUTE, "real", "minuteNow.getDate() + minuteNow.getHours() / 24"),
    "DAY_0_30_HOUR": (MINUTE, "real", "minuteNow.getDate() - 1 + minuteNow.getHours() / 24"),
    "IS_DAYLIGHT_SAVING_TIME": (MINUTE, "int", "Wff.isDst(minuteNow) ? 1 : 0"),
    "TIMEZONE_OFFSET": (MINUTE, "real", "Wff.zoneMinutes(minuteNow, false) / 60"),
    "TIMEZONE_OFFSET_DST": (MINUTE, "real", "Wff.zoneMinutes(minuteNow, true) / 60"),
    "TIMEZONE_OFFSET_MINUTES": (MINUTE, "int", "Wff.zoneMinutes(minuteNow, false)"),
    "TIMEZONE_OFFSET_MINUTES_DST": (MINUTE, "int", "Wff.zoneMinutes(minuteNow, true)"),
    "DAY": (DAY, "int", "dayNow.getDate()"),
    "DAY_Z": (DAY, "string", "Wff.pad(dayNow.getDate())"),
    "DAY_0_30": (DAY, "int", "dayNow.getDate() - 1"),
    "DAY_OF_YEAR": (DAY, "int", "Wff.dayOfYear(dayNow)"),
    "DAY_OF_WEEK": (DAY, "int", "dayNow.getDay() + 1"),
    "DAY_OF_WEEK_F": (DAY, "string", "locale.standaloneDayName(dayNow.getDay(), 0)"),
    "DAY_OF_WEEK_S": (DAY, "string", "locale.standaloneDayName(dayNow.getDay(), 1)"),
    "FIRST_DAY_OF_WEEK": (LOCALE, "int", "locale.firstDayOfWeek % 7 + 1"),
    "DAYS_IN_MONTH": (DAY, "int", "new Date(dayNow.getFullYear(), dayNow.getMonth() + 1, 0).getDate()"),
    "MONTH": (DAY, "int", "dayNow.getMonth() + 1"),
    "MONTH_Z": (DAY, "string", "Wff.pad(dayNow.getMonth() + 1)"),
    "MONTH_F": (DAY, "string", "locale.standaloneMonthName(dayNow.getMonth(), 0)"),
    "MONTH_S": (DAY, "string", "locale.standaloneMonthName(dayNow.getMonth(), 1)"),
    "MONTH_DAY": (DAY, "real", "dayNow.getMonth() + 1 + (dayNow.getDate() - 1) / 31"),
    "MONTH_0_11": (DAY, "int", "dayNow.getMonth()"),
    "MONTH_0_11_DAY": (DAY, "real", "dayNow.getMonth() + (dayNow.getDate() - 1) / 31"),
    "YEAR": (DAY, "int", "dayNow.getFullYear()"),
    "YEAR_S": (DAY, "int", "dayNow.getFullYear() % 100"),
    "YEAR_MONTH": (DAY, "real", "dayNow.getFullYear() + dayNow.getMonth() / 12"),
    "YEAR_MONTH_DAY": (DAY, "real", "dayNow.getFullYear() + (dayNow.getMonth() + (dayNow.getDate() - 1) / 31) / 12"),
    "WEEK_IN_MONTH": (DAY, "int", "Wff.weekInMonth(dayNow, locale.firstDayOfWeek)"),
    "WEEK_IN_YEAR": (DAY, "int", "Wff.weekInYear(dayNow)"),
    "MOON_PHASE_POSITION": (DAY, "real", "Wff.moonAge(dayNow)"),
    "MOON_PHASE_TYPE": (DAY, "int", "Wff.moonType(dayNow)"),
    "IS_24_HOUR_MODE": (LOCALE, "int", "hour12 ? 0 : 1"),
    "AMPM_POSITION": (LOCALE, "int", "/^a/i.test(locale.timeFormat(1)) ? 0 : 1"),
    "LANGUAGE_CODE": (LOCALE, "string", "locale.name.split('_')[0]"),
    "LANGUAGE_COUNTRY_CODE": (LOCALE, "string", "locale.name"),
    "LANGUAGE_LOCALE_NAME": (LOCALE, "string", "locale.nativeLanguageName"),
    "LANGUAGE_TEXT_DIRECTION": (LOCALE, "int", "locale.textDirection === Qt.RightToLeft ? 1 : 0"),
}

WATCH = {
    "BATTERY_PERCENT": "data.batteryPercent",
    "BATTERY_CHARGING_STATUS": "(data.batteryCharging ? 1 : 0)",
    "BATTERY_IS_LOW": "(data.batteryPercent <= 15 ? 1 : 0)",
    "STEP_COUNT": "data.steps",
    "STEP_GOAL": "data.stepGoal",
    "STEP_PERCENT": "Math.round(data.steps * 100 / data.stepGoal)",
    "HEART_RATE": "data.heartRate",
    "HEART_RATE_Z": "Wff.pad(data.heartRate)",
    "UNREAD_NOTIFICATION_COUNT": "data.notifications",
    "ACCELEROMETER_IS_SUPPORTED": "0",
    "ACCELEROMETER_X": "0", "ACCELEROMETER_Y": "0", "ACCELEROMETER_Z": "0",
    "ACCELEROMETER_ANGLE_X": "0", "ACCELEROMETER_ANGLE_Y": "0", "ACCELEROMETER_ANGLE_Z": "0",
    "ACCELEROMETER_ANGLE_XY": "0",
    "WEATHER.IS_AVAILABLE": "(data.weatherAvailable ? 1 : 0)",
    "WEATHER.IS_ERROR": "0",
    "WEATHER.CONDITION": "data.currentCondition",
    "WEATHER.CONDITION_NAME": "Wff.conditionNames[data.currentCondition]",
    "WEATHER.IS_DAY": "(data.weatherIsDay ? 1 : 0)",
    "WEATHER.TEMPERATURE": "data.currentTemperature",
    "WEATHER.TEMPERATURE_LOW": "data.weatherLow(0)",
    "WEATHER.TEMPERATURE_HIGH": "data.weatherHigh(0)",
    "WEATHER.TEMPERATURE_UNIT": "(data.fahrenheit ? 2 : 1)",
    "WEATHER.LAST_UPDATED": "(data.weatherUpdated * 1000)",
    "WEATHER.WEATHER.LAST_UPDATED": "(data.weatherUpdated * 1000)",
    "WEATHER.UV_INDEX": "Math.max(0, data.uv)",
    "WEATHER.WEATHER.UV_INDEX": "Math.max(0, data.uv)",
    "WEATHER.HOURS.n.IS_AVAILABLE": "(data.hourAvailable({n}) ? 1 : 0)",
    "WEATHER.HOURS.n.CONDITION": "data.hourCondition({n})",
    "WEATHER.HOURS.n.IS_DAY": "(data.hourIsDay({n}) ? 1 : 0)",
    "WEATHER.HOURS.n.TEMPERATURE": "data.hourTemperature({n})",
    "WEATHER.HOURS.n.CONDITION_NAME": "Wff.conditionNames[data.hourCondition({n})]",
    "WEATHER.HOURS.n.UV_INDEX": "0",
    "WEATHER.DAYS.n.IS_AVAILABLE": "(data.weatherDays > {n} ? 1 : 0)",
    "WEATHER.DAYS.n.CONDITION_DAY": "data.weatherCondition({n})",
    "WEATHER.DAYS.n.CONDITION_DAY_NAME": "data.weatherName({n})",
    "WEATHER.DAYS.n.CONDITION_NIGHT": "data.weatherCondition({n})",
    "WEATHER.DAYS.n.CONDITION_NIGHT_NAME": "data.weatherName({n})",
    "WEATHER.DAYS.n.TEMPERATURE_LOW": "data.weatherLow({n})",
    "WEATHER.DAYS.n.TEMPERATURE_HIGH": "data.weatherHigh({n})",
}

# What of it the face has to ask for
NEEDS = {
    "STEP_COUNT": "steps", "STEP_PERCENT": "steps", "HEART_RATE": "heartRate", "HEART_RATE_Z": "heartRate",
    "UNREAD_NOTIFICATION_COUNT": "notifications",
}

APPROXIMATED = {
    "MILLISECOND": "drawn 15 times a second while the display is on, which costs power",
    "SECOND_MILLISECOND": "drawn 15 times a second while the display is on, which costs power",
    "AMPM_STRING_SHORT": "as long as AMPM_STRING",
    "WEEK_IN_YEAR": "the ISO week",
    "STEP_COUNT": "counted while a face with steps is shown, from midnight or the last reading before it",
    "STEP_PERCENT": "counted while a face with steps is shown, from midnight or the last reading before it",
    "HEART_RATE": "one reading in ten minutes, only while the display is on",
    "HEART_RATE_Z": "one reading in ten minutes, only while the display is on",
    "WEATHER.IS_DAY": "from 6 to 18 o'clock, where the phone does not say it",
    "WEATHER.TEMPERATURE": "today's highest, where the phone does not send the temperature now",
    "WEATHER.LAST_UPDATED": "the time of the last synchronization",
    "WEATHER.WEATHER.LAST_UPDATED": "the time of the last synchronization",
    "WEATHER.CONDITION_NAME": "in English",
    "WEATHER.DAYS.n.CONDITION_DAY_NAME": "in English",
    "WEATHER.DAYS.n.CONDITION_NIGHT_NAME": "in English, that of the day",
    "WEATHER.DAYS.n.CONDITION_NIGHT": "that of the day",
    "MOON_PHASE_POSITION": "from the mean length of a lunation",
    "MOON_PHASE_TYPE": "from the mean length of a lunation",
    "WEATHER.UV_INDEX": "0 where the phone sends none",
    "WEATHER.WEATHER.UV_INDEX": "0 where the phone sends none",
    **{f"WEATHER.HOURS.n.{x}": "steps of three hours, if the phone sends them"
       for x in ("IS_AVAILABLE", "CONDITION", "IS_DAY", "TEMPERATURE", "CONDITION_NAME", "UV_INDEX")},
    **{f"ACCELEROMETER_{x}": "0, the watch at rest"
       for x in ("IS_SUPPORTED", "X", "Y", "Z", "ANGLE_X", "ANGLE_Y", "ANGLE_Z", "ANGLE_XY")},
}

REFUSED = {
    "BATTERY_TEMPERATURE_CELSIUS": "AsteroidOS gives faces no battery temperature",
    "BATTERY_TEMPERATURE_FAHRENHEIT": "AsteroidOS gives faces no battery temperature",
    "MOON_PHASE_TYPE_STRING": "not implemented",
    "TIMEZONE": "QML has no name of the time zone",
    "TIMEZONE_ABB": "QML has no name of the time zone",
    "TIMEZONE_ID": "QML has no name of the time zone",
    "WEATHER.CHANCE_OF_PRECIPITATION": "AsteroidOS has no chance of precipitation",
    "WEATHER.DAYS.n.UV_INDEX": "AsteroidOS has no UV index",
    "WEATHER.DAYS.n.CHANCE_OF_PRECIPITATION": "AsteroidOS has no chance of precipitation",
    "WEATHER.DAYS.n.CHANCE_OF_PRECIPITATION_NIGHT": "AsteroidOS has no chance of precipitation",
}

COMPLICATION = {
    "TEXT": "text", "TITLE": "title",
    "MONOCHROMATIC_IMAGE": "icon", "MONOCHROMATIC_IMAGE_AMBIENT": "icon",
    "SMALL_IMAGE": "icon", "SMALL_IMAGE_AMBIENT": "icon",
    "RANGED_VALUE_VALUE": "value", "RANGED_VALUE_MIN": "minimum", "RANGED_VALUE_MAX": "maximum",
    "GOAL_PROGRESS_VALUE": "value", "GOAL_PROGRESS_TARGET_VALUE": "maximum",
}


# Sources of short numbers
NUMBERS = {n for n, (_, kind, _) in CLOCK.items() if kind == "int" or n.endswith("_Z")} | {
    n for n in WATCH if not n.endswith(("_NAME", "LAST_UPDATED"))}


def canonical(name):
    """WEATHER.HOURS.3.IS_DAY -> ("WEATHER.HOURS.n.IS_DAY", 3)"""
    match = re.fullmatch(r"(WEATHER\.(?:HOURS|DAYS))\.(\d+)\.(\w+)", name)
    return (f"{match[1]}.n.{match[3]}", int(match[2])) if match else (name, None)


def known():
    return set(CLOCK) | set(WATCH) | set(REFUSED)
