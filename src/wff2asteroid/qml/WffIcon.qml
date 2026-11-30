// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import QtQuick.Shapes

// Icons of the sources a complication can have, drawn for this converter on 24 x 24
Item {
    id: root

    property string name
    property color color: "white"
    readonly property var paths: ({
        "battery": "M9 2 H15 V4 H18 V22 H6 V4 H9 Z",
        "heart": "M12 21 C4 15 2 11 2 8 A5 5 0 0 1 12 6.5 A5 5 0 0 1 22 8 C22 11 20 15 12 21 Z",
        "steps": "M2 17 V8 C4 9.5 6 9 7 7 L12 11.5 C14 13.5 17 13.5 20 14.5 C21.5 15 22 16 22 18 H2 Z M2 19.5 H22 V21 H2 Z",
        "bell": "M12 2 A2 2 0 0 1 13.5 4.2 A6 6 0 0 1 18 10 V15 L20 18 H4 L6 15 V10 A6 6 0 0 1 10.5 4.2 A2 2 0 0 1 12 2 Z M9.5 19.5 H14.5 A2.5 2.5 0 0 1 9.5 19.5 Z",
        "calendar": "M6 2 H8 V4 H16 V2 H18 V4 H21 V22 H3 V4 H6 Z M5 9 V20 H19 V9 Z",
        "sun": "M12 7 A5 5 0 1 1 12 17 A5 5 0 1 1 12 7 Z M11 1 H13 V5 H11 Z M11 19 H13 V23 H11 Z M1 11 H5 V13 H1 Z M19 11 H23 V13 H19 Z",
        "temperature": "M12 2 A3 3 0 0 1 15 5 V13 A5 5 0 1 1 9 13 V5 A3 3 0 0 1 12 2 Z"
    })

    Shape {
        width: 24
        height: 24
        scale: root.width / 24
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        visible: root.name in root.paths

        ShapePath {
            fillColor: root.color
            strokeWidth: -1
            PathSvg { path: root.paths[root.name] || "" }
        }
    }
}
