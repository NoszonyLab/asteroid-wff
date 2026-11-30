import QtQuick
import Watch

// Stands for MainScreen.qml of asteroid-launcher: a face finds the same names in its context.
// Arguments after --: the face, a JSON file with states, the directory for the pictures.
Window {
    id: window

    property var states: []
    property int at: -1
    property string output
    readonly property var current: at >= 0 && at < states.length ? states[at] : ({})
    property bool displayAmbient: false
    property bool nightstand: false

    width: 450
    height: 450
    visible: true
    color: "#204020"

    QtObject { id: desktop }
    QtObject { id: wallClock; property var time: new Date() }
    QtObject { id: use12H; property bool value: false }
    QtObject {
        id: burnInProtectionManager
        function setActiveWatchFaceArea(x, y, w, h) { console.info("area", x, y, w, h) }
    }

    function next() {
        at++
        if (at >= states.length) {
            Qt.quit()
            return
        }
        var s = current
        wallClock.time = new Date(s.time)
        displayAmbient = s.ambient === true
        use12H.value = s.hour12 === true
        Watch.conf = s.conf || {}
        Watch.battery = s.battery === undefined ? 80 : s.battery
        Watch.charging = s.charging === true
        Watch.steps = s.steps || 0
        Watch.heartRate = s.heartRate || 0
        Watch.notifications = s.notifications || 0
        frame.width = frame.height = s.size || 450
        face.active = false
        face.active = true
        // A sensor and the time tell something after the face is there
        wallClock.time = new Date(s.time)
        settings.sourceComponent = s.settings ? face.item.settingsPage : null
        wait.restart()
    }

    Item {
        id: frame
        width: 450
        height: 450
        clip: true

        // As in the launcher: the wallpaper, and black over it in ambient mode
        Item {
            id: wallpaper
            readonly property string kind: window.current.wallpaper || "black"
            anchors.fill: parent
            visible: kind !== "none"

            Rectangle { anchors.fill: parent; color: wallpaper.kind === "light" ? "#f0f0f0" : wallpaper.kind === "dark" ? "#101830" : wallpaper.kind === "busy" ? "#808080" : "black" }
            Repeater {
                model: wallpaper.kind === "busy" ? 15 * 15 : 0
                Rectangle {
                    required property int index
                    x: index % 15 * 30
                    y: Math.floor(index / 15) * 30
                    width: 30
                    height: 30
                    color: Qt.hsla((index * 37 % 100) / 100, 0.6, 0.15 + (index * 53 % 70) / 100, 1)
                }
            }
            Rectangle { anchors.fill: parent; color: "black"; visible: window.displayAmbient }
        }
        Loader { id: face; anchors.fill: parent; visible: !settings.sourceComponent }
        Rectangle { anchors.fill: parent; color: "black"; visible: settings.sourceComponent !== null }
        Loader { id: settings; width: parent.width; height: Math.max(parent.height, item ? item.implicitHeight : 0) }
    }

    Timer {
        id: wait
        interval: 250
        onTriggered: last.restart()
    }
    Timer {
        id: last
        interval: 100
        onTriggered: frame.grabToImage(function(result) {
            result.saveToFile(window.output + "/" + window.current.name + ".png")
            window.next()
        })
    }

    Component.onCompleted: {
        var args = Qt.application.arguments, from = args.indexOf("--")
        output = args[from + 3]
        var request = new XMLHttpRequest()
        request.open("GET", "file://" + args[from + 2], false)
        request.send()
        states = JSON.parse(request.responseText)
        face.source = "file://" + args[from + 1]
        next()
    }
}
