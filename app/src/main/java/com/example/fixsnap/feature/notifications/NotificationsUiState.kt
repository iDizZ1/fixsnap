package com.example.fixsnap.feature.notifications

import androidx.annotation.StringRes

data class NotificationsUiState(
    val groups: List<NotificationGroup>,
    val unread: Set<NotificationEvent>,
)

data class NotificationGroup(@param:StringRes val title: Int, val entries: List<NotificationEntry>)

data class NotificationEntry(
    val event: NotificationEvent,
    @param:StringRes val title: Int,
    @param:StringRes val detail: Int,
    val time: String,
)

enum class NotificationEvent { OUTLET, COMPARE, CHECKOUT, CHECK_IN, REPLY, LEAK, INSPECTION, INVITE, INVENTORY }

sealed interface NotificationsAction {
    data object Back : NotificationsAction
    data object MarkAllRead : NotificationsAction
    data class Open(val event: NotificationEvent) : NotificationsAction
}
