import QtQuick
import Watch

QtObject {
    property bool active
    property QtObject reading: QtObject { property int bpm: Watch.heartRate }
    onActiveChanged: if (active) readingChanged()
    Component.onCompleted: if (active) readingChanged()
}
