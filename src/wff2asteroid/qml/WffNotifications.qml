// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
import QtQuick
import org.nemomobile.lipstick

Item {
    readonly property int count: model.itemCount

    NotificationListModel { id: model }
}
