import QtQuick
import Watch

QtObject {
    enum State { Unknown, Charging, Discharging, NotCharging, Full }
    readonly property int value: Watch.charging ? MceBatteryState.Charging : MceBatteryState.Discharging
}
