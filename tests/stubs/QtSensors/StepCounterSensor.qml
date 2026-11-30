import QtQuick
import Watch

QtObject {
    property bool active
    property QtObject reading: QtObject { property int steps: Watch.steps }
    property int steps: Watch.steps
    onStepsChanged: readingChanged()
    Component.onCompleted: readingChanged()
}
