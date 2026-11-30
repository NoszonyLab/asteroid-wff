pragma Singleton
import QtQuick

// The watch of the tests: everything a stub hands out
QtObject {
    property var conf: ({})
    property int battery: 80
    property bool charging: false
    property int steps: 0
    property int heartRate: 0
    property int notifications: 0
    property int stepSensors: 0
    property int heartSensors: 0
    property int sensorsDestroyed: 0

    function set(key, value) {
        var next = Object.assign({}, conf)
        next[key] = value
        conf = next
    }
}
