package com.example.fixsnap.feature.notifications

import com.example.fixsnap.R
import com.example.fixsnap.feature.notifications.NotificationEvent.*

internal object NotificationsPreviewData {
    val Inbox = NotificationsUiState(
        listOf(
            NotificationGroup(R.string.notifications_today, listOf(
                NotificationEntry(OUTLET, R.string.notifications_outlet, R.string.notifications_outlet_detail, "12:41"),
                NotificationEntry(COMPARE, R.string.notifications_compare, R.string.notifications_compare_detail, "12:05"),
                NotificationEntry(CHECKOUT, R.string.notifications_checkout, R.string.notifications_checkout_detail, "09:00"),
            )),
            NotificationGroup(R.string.notifications_yesterday, listOf(
                NotificationEntry(CHECK_IN, R.string.notifications_checkin, R.string.notifications_checkin_detail, "18:20"),
                NotificationEntry(REPLY, R.string.notifications_reply, R.string.notifications_reply_detail, "14:02"),
                NotificationEntry(LEAK, R.string.notifications_leak, R.string.notifications_leak_detail, "11:22"),
            )),
            NotificationGroup(R.string.notifications_earlier, listOf(
                NotificationEntry(INSPECTION, R.string.notifications_inspection, R.string.notifications_inspection_detail, "17.10"),
                NotificationEntry(INVITE, R.string.notifications_invite, R.string.notifications_invite_detail, "15.10"),
                NotificationEntry(INVENTORY, R.string.property_review_sent, R.string.notifications_inventory_detail, "12.10"),
            )),
        ),
        unread = setOf(OUTLET, COMPARE, CHECKOUT, CHECK_IN),
    )
    val Read = Inbox.copy(unread = emptySet())
}
