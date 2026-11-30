import QtQuick
import Watch

QtObject {
    property string key
    property var defaultValue
    property var value: stored
    readonly property var stored: Watch.conf[key] === undefined ? defaultValue : Watch.conf[key]

    onValueChanged: {
        if (value !== stored) {
            Watch.set(key, value)
            value = Qt.binding(function() { return stored })
        }
    }
}
