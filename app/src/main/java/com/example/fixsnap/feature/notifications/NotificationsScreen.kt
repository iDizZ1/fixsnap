package com.example.fixsnap.feature.notifications

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowLeft
import androidx.compose.material.icons.outlined.AccessTime
import androidx.compose.material.icons.outlined.Build
import androidx.compose.material.icons.outlined.CameraAlt
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.PersonAddAlt
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material.icons.outlined.WaterDrop
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.compositeOver
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun NotificationsScreen(state: NotificationsUiState, onAction: (NotificationsAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            Row(
                Modifier.fillMaxWidth().padding(end = Spacing.X2),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                IconButton(onClick = { onAction(NotificationsAction.Back) }) {
                    Icon(Icons.AutoMirrored.Rounded.KeyboardArrowLeft, stringResource(R.string.onboarding_back))
                }
                Text(
                    stringResource(R.string.navigation_notifications), Modifier.weight(1f),
                    style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.End,
                )
                TextButton(onClick = { onAction(NotificationsAction.MarkAllRead) }, enabled = state.unread.isNotEmpty()) {
                    Text(stringResource(R.string.notifications_mark_all), style = MaterialTheme.typography.titleSmall)
                }
            }
            Column(
                Modifier.fillMaxSize().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding).padding(top = Spacing.X2, bottom = Spacing.X4),
                verticalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                state.groups.forEach { group ->
                    Text(stringResource(group.title), style = AppText.Text13Strong, color = AppTheme.extra.muted)
                    Surface(color = colors.surface, shape = MaterialTheme.shapes.large) {
                        Column {
                            group.entries.forEachIndexed { index, entry ->
                                val unread = entry.event in state.unread
                                if (index > 0) {
                                    Box(Modifier.fillMaxWidth().background(notificationBackground(unread))) {
                                        HorizontalDivider(
                                            Modifier.padding(start = Spacing.X8 * 2 + Spacing.X1, end = Spacing.X4),
                                            color = colors.surfaceVariant,
                                        )
                                    }
                                }
                                NotificationRow(entry, unread) { onAction(NotificationsAction.Open(entry.event)) }
                            }
                        }
                    }
                }
                Text(
                    stringResource(R.string.notifications_open_hint),
                    Modifier.fillMaxWidth().padding(top = Spacing.X1),
                    style = AppText.Text13, textAlign = TextAlign.Center, color = AppTheme.extra.muted,
                )
            }
        }
    }
}

@Composable
private fun NotificationRow(entry: NotificationEntry, unread: Boolean, onOpen: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val extra = AppTheme.extra
    val symbol = when (entry.event) {
        NotificationEvent.OUTLET -> Icons.Outlined.WarningAmber
        NotificationEvent.COMPARE -> Icons.Rounded.AutoAwesome
        NotificationEvent.CHECKOUT -> Icons.Outlined.AccessTime
        NotificationEvent.CHECK_IN -> Icons.Outlined.VerifiedUser
        NotificationEvent.REPLY -> Icons.Outlined.Build
        NotificationEvent.LEAK -> Icons.Outlined.WaterDrop
        NotificationEvent.INSPECTION -> Icons.Outlined.CameraAlt
        NotificationEvent.INVITE -> Icons.Outlined.PersonAddAlt
        NotificationEvent.INVENTORY -> Icons.Outlined.Description
    }
    val (iconColor, iconBackground) = when (entry.event) {
        NotificationEvent.OUTLET, NotificationEvent.LEAK -> colors.error to extra.dangerLight
        NotificationEvent.COMPARE -> extra.ai to extra.aiLight
        NotificationEvent.CHECKOUT -> extra.warning to extra.warningLight
        NotificationEvent.CHECK_IN, NotificationEvent.INVITE -> extra.success to extra.successLight
        NotificationEvent.REPLY, NotificationEvent.INSPECTION -> colors.primary to colors.primaryContainer
        NotificationEvent.INVENTORY -> colors.onSurface to colors.surfaceVariant
    }
    Surface(
        onClick = onOpen,
        color = notificationBackground(unread),
    ) {
        Row(
            Modifier.fillMaxWidth().padding(Spacing.X4),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3), verticalAlignment = Alignment.Top,
        ) {
            IconDisc(symbol, Spacing.X5 * 2, iconBackground, iconColor)
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        stringResource(entry.title), Modifier.weight(1f),
                        style = if (unread) MaterialTheme.typography.titleSmall else MaterialTheme.typography.bodyMedium,
                    )
                    Text(entry.time, style = MaterialTheme.typography.bodySmall, color = if (unread) colors.primary else extra.muted)
                }
                Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                    Text(stringResource(entry.detail), Modifier.weight(1f), style = MaterialTheme.typography.bodySmall, color = extra.muted)
                    if (unread) Box(Modifier.size(Spacing.X2).background(colors.primary, CircleShape))
                }
            }
        }
    }
}

@Composable
private fun notificationBackground(unread: Boolean) = MaterialTheme.colorScheme.run {
    if (unread) primaryContainer.copy(alpha = 0.46f).compositeOver(surface) else surface
}

@Preview(name = "n12", showBackground = true, widthDp = 390, heightDp = 940)
@Composable
private fun NotificationsPreview() {
    FixsnapTheme { NotificationsScreen(NotificationsPreviewData.Inbox, {}) }
}

@Preview(name = "Все прочитаны", showBackground = true, widthDp = 390, heightDp = 940)
@Composable
private fun ReadNotificationsPreview() {
    FixsnapTheme { NotificationsScreen(NotificationsPreviewData.Read, {}) }
}
