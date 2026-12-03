package com.example.fixsnap.feature.compare

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.NotificationsNone
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.AssistantNotice
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.InspectionCard
import com.example.fixsnap.ui.components.InspectionLayout
import com.example.fixsnap.ui.components.InspectionProgressBar
import com.example.fixsnap.ui.components.InspectionSubmit
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.components.inventoryQuantityString
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun CompareProgressScreen(
    state: CompareProgressUiState,
    onAction: (CompareProgressAction) -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = MaterialTheme.colorScheme
    InspectionLayout(
        title = stringResource(R.string.compare_loading_title),
        subtitle = stringResource(R.string.compare_loading_dates, state.before, state.after),
        onBack = { onAction(CompareProgressAction.BACK) },
        modifier = modifier,
        footer = {
            InspectionSubmit(
                stringResource(R.string.compare_start_marking), { onAction(CompareProgressAction.OPEN_MARKING) },
                enabled = state.ready, hint = if (state.ready) null else stringResource(R.string.compare_loading_disabled_hint),
            )
        },
    ) {
        InspectionCard(color = AppTheme.extra.aiLight) {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.Top) {
                IconDisc(Icons.Rounded.AutoAwesome, Spacing.X8, AppTheme.extra.ai, colors.onSecondary)
                Column(Modifier.weight(1f)) {
                    Text(stringResource(R.string.compare_loading_pairs, state.pairs), style = MaterialTheme.typography.titleMedium)
                    Text(stringResource(R.string.compare_loading_align), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                }
                Text(stringResource(R.string.compare_percent, state.percentage), style = MaterialTheme.typography.titleMedium, color = AppTheme.extra.ai)
            }
            InspectionProgressBar(
                state.percentage / 100f, modifier = Modifier.padding(top = Spacing.X1),
                color = AppTheme.extra.ai, trackColor = colors.surface,
            )
            if (!state.ready) {
                Text(stringResource(R.string.compare_loading_time), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
            }
        }
        Text(stringResource(R.string.compare_loading_rooms), style = MaterialTheme.typography.titleLarge)
        Surface(color = colors.surface, shape = MaterialTheme.shapes.medium) {
            Column(Modifier.fillMaxWidth().padding(horizontal = Spacing.X4, vertical = Spacing.X1)) {
                state.rooms.forEachIndexed { index, room ->
                    ComparisonRoom(room)
                    if (index < state.rooms.lastIndex) {
                        HorizontalDivider(Modifier.padding(start = Spacing.X8 + Spacing.X6), color = AppTheme.extra.fill)
                    }
                }
            }
        }
        if (!state.ready) {
            AssistantNotice(
                stringResource(R.string.compare_loading_notice),
                icon = Icons.Rounded.NotificationsNone, tint = AppTheme.extra.muted, color = colors.surface,
            )
        }
    }
}

@Composable
private fun ComparisonRoom(room: CompareProgressRoom) {
    val colors = MaterialTheme.colorScheme
    val progress = room.progress
    Row(
        Modifier.fillMaxWidth().heightIn(min = Spacing.X8 * 2).padding(vertical = Spacing.X2),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        PhotoPlaceholder(Modifier.size(Spacing.X8 + Spacing.X2).alpha(if (progress == CompareRoomProgress.Queued) 0.55f else 1f))
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    stringResource(room.name), Modifier.weight(1f),
                    style = MaterialTheme.typography.titleMedium,
                    color = if (progress == CompareRoomProgress.Queued) AppTheme.extra.muted else colors.onSurface,
                )
                if (progress is CompareRoomProgress.Running) {
                    Text(
                        stringResource(R.string.compare_loading_room_photos, progress.finished, progress.total),
                        style = MaterialTheme.typography.labelMedium, color = colors.primary,
                    )
                }
            }
            when (progress) {
                is CompareRoomProgress.Done -> {
                    val text = if (progress.changes == 0) {
                        stringResource(R.string.compare_loading_no_changes)
                    } else {
                        stringResource(
                            R.string.compare_loading_done,
                            inventoryQuantityString(R.array.property_room_changes, progress.changes),
                        )
                    }
                    Text(text, style = MaterialTheme.typography.bodySmall, color = if (progress.changes == 0) AppTheme.extra.success else AppTheme.extra.ai)
                }
                is CompareRoomProgress.Running -> InspectionProgressBar(
                    if (progress.total > 0) progress.finished.toFloat() / progress.total else 0f,
                    modifier = Modifier.fillMaxWidth(0.75f), trackColor = AppTheme.extra.fill, thickness = Spacing.X1 + Spacing.X1 / 2,
                )
                CompareRoomProgress.Queued -> Text(
                    stringResource(R.string.compare_loading_queued), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted,
                )
            }
        }
        if (progress is CompareRoomProgress.Done) {
            if (progress.changes == 0) {
                IconDisc(Icons.Rounded.Check, Spacing.X6, AppTheme.extra.successLight, AppTheme.extra.success)
            } else {
                StatusChip(progress.changes.toString(), style = StatusChipStyle.AI)
            }
        }
    }
}

@Preview(name = "n15c · Сравнение осмотров", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun CompareProgressPreview() {
    FixsnapTheme { CompareProgressScreen(CompareProgressPreviewData.Loading, {}) }
}

@Preview(name = "Сравнение завершено", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun CompareProgressCompletedPreview() {
    FixsnapTheme { CompareProgressScreen(CompareProgressPreviewData.Completed, {}) }
}
