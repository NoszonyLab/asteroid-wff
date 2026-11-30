import QtQuick
import Watch

QtObject {
    id: root

    property string key
    property var defaultValue
    property var value
    readonly property var stored: Watch.conf[key] === undefined ? defaultValue : Watch.conf[key]
    // Goes on after an assignment, also of the same value
    readonly property Binding follow: Binding { target: root; property: "value"; value: root.stored }

    onValueChanged: if (value !== stored && value !== undefined) Watch.set(key, value)
}
