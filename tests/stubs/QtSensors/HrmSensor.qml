import QtQuick
import Watch

QtObject {
    property bool active
    property QtObject reading: QtObject { property int bpm: Watch.heartRate }
    onActiveChanged: {
        Watch.heartSensors += active ? 1 : -1
        if (active) readingChanged()
    }
    Component.onDestruction: if (active) Watch.heartSensors--
}
