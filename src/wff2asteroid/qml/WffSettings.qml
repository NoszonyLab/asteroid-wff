// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import org.asteroid.controls

// The face's page in the settings: a tap on a row goes to its next option.
// rows is [{ title, config, options: [{ id, label }] }]
Item {
    id: root

    property var rows: []

    implicitHeight: column.height + Dims.l(20)

    Column {
        id: column

        width: parent.width

        Repeater {
            model: root.rows.length

            Item {
                id: row

                required property int index
                readonly property var entry: root.rows[index]
                readonly property int chosen: {
                    for (var i = 0; i < entry.options.length; i++)
                        if (String(entry.config.value) === entry.options[i].id)
                            return i
                    return 0
                }

                width: column.width
                height: Dims.l(24)

                Column {
                    anchors.centerIn: parent
                    width: Dims.l(76)

                    Label {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: row.entry.title
                        font.pixelSize: Dims.l(6)
                        opacity: 0.7
                    }
                    Label {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: row.entry.options[row.chosen].label
                        font.pixelSize: Dims.l(8)
                    }
                }

                MouseArea {
                    anchors.fill: parent
                    onClicked: row.entry.config.value = row.entry.options[(row.chosen + 1) % row.entry.options.length].id
                }
            }
        }
    }
}
