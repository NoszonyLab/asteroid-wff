import QtQuick
import Watch

QtObject {
    property bool active
    property QtObject reading: QtObject { property int steps: Watch.steps }
    property int steps: Watch.steps

    onStepsChanged: if (active) readingChanged()
    onActiveChanged: {
        Watch.stepSensors += active ? 1 : -1
        if (active) readingChanged()
    }
    Component.onDestruction: if (active) Watch.stepSensors--
}
