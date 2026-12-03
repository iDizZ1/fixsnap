package com.example.fixsnap.feature.inspection

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.Send
import androidx.compose.material.icons.rounded.AccessTime
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.KeyboardArrowDown
import androidx.compose.material.icons.rounded.KeyboardArrowUp
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.Avatar
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.InspectionCard
import com.example.fixsnap.ui.components.InspectionLayout
import com.example.fixsnap.ui.components.InspectionProgressBar
import com.example.fixsnap.ui.components.InspectionSubmit
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing
import kotlin.math.roundToInt

@Composable
fun InspectionTaskScreen(state: InspectionTaskUiState, onAction: (InspectionTaskAction) -> Unit, modifier: Modifier = Modifier) {
    val total = state.rooms.sumOf { it.angleCount }
    val captured = state.rooms.sumOf { it.captured }
    val progress = if (total > 0) (captured.toFloat() / total).coerceIn(0f, 1f) else 0f
    val complete = total > 0 && total == captured
    InspectionLayout(
        title = stringResource(R.string.inspection_task_title),
        onBack = { onAction(InspectionTaskAction.Back) },
        modifier = modifier,
        footer = {
            InspectionSubmit(
                stringResource(if (complete) R.string.inspection_send else R.string.inspection_continue),
                { onAction(if (complete) InspectionTaskAction.Send else InspectionTaskAction.ContinueCapture) },
                icon = if (complete) Icons.AutoMirrored.Rounded.Send else Icons.Rounded.CameraAlt,
                hint = if (complete) null else stringResource(R.string.inspection_send_disabled_hint),
            )
        },
    ) {
        TaskDetails(state)
        Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(stringResource(R.string.inspection_captured_total, captured, total), style = MaterialTheme.typography.titleMedium)
                Text(
                    stringResource(R.string.compare_percent, (progress * 100).roundToInt()),
                    style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary,
                )
            }
            InspectionProgressBar(progress)
        }
        state.rooms.forEach { room ->
            TaskRoom(state, room, onAction)
        }
    }
}

@Composable
private fun TaskDetails(state: InspectionTaskUiState) {
    val colors = MaterialTheme.colorScheme
    InspectionCard {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            Avatar(stringResource(state.ownerInitials), size = Spacing.X8 - Spacing.X1)
            Column {
                Text(stringResource(R.string.inspection_task_owner), style = MaterialTheme.typography.titleMedium)
                Text(stringResource(state.address), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
            }
        }
        StatusChip(
            stringResource(R.string.inspection_task_due, state.dueDate, stringResource(state.daysLeft)),
            modifier = Modifier.padding(top = Spacing.X1), style = StatusChipStyle.WORN, icon = Icons.Rounded.AccessTime,
        )
        if (state.comment != null) {
            Text(
                state.comment, modifier = Modifier.fillMaxWidth().clip(MaterialTheme.shapes.small)
                    .background(colors.background).padding(horizontal = Spacing.X3, vertical = Spacing.X2),
                maxLines = 1, overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.bodySmall,
            )
        }
    }
}

@Composable
private fun TaskRoom(state: InspectionTaskUiState, room: InspectionTaskRoom, onAction: (InspectionTaskAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val expanded = state.expandedRoom == room.name
    val complete = room.captured == room.angleCount
    Surface(
        Modifier.fillMaxWidth(), color = colors.surface, shape = MaterialTheme.shapes.medium,
        border = if (expanded) BorderStroke(Spacing.X1 / 3, colors.primary) else null,
    ) {
        Column(Modifier.padding(horizontal = Spacing.X3)) {
            Row(
                modifier = Modifier.fillMaxWidth().clickable(
                    enabled = !complete, onClick = { onAction(InspectionTaskAction.ToggleRoom(room.name)) },
                ).padding(vertical = Spacing.X2),
                horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                PhotoPlaceholder(Modifier.size(Spacing.X8 + Spacing.X3))
                Column(Modifier.weight(1f)) {
                    Text(stringResource(room.name), style = MaterialTheme.typography.titleMedium)
                    Text(
                        stringResource(R.string.inspection_room_progress, room.captured, room.angleCount),
                        style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted,
                    )
                }
                if (complete) {
                    IconDisc(Icons.Rounded.Check, Spacing.X6, AppTheme.extra.successLight, AppTheme.extra.success)
                } else {
                    Icon(if (expanded) Icons.Rounded.KeyboardArrowUp else Icons.Rounded.KeyboardArrowDown, null, tint = AppTheme.extra.muted)
                }
            }
            if (expanded) {
                room.angles.forEach { angle ->
                    HorizontalDivider(color = AppTheme.extra.fill)
                    TaskAngleRow(angle, state.referenceDate) { onAction(InspectionTaskAction.CaptureAngle(angle)) }
                }
            }
        }
    }
}

@Composable
private fun TaskAngleRow(angle: InspectionAngle, referenceDate: String, onCapture: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Row(
        modifier = Modifier.fillMaxWidth().clickable(enabled = angle.next, onClick = onCapture).padding(vertical = Spacing.X2),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        PhotoPlaceholder(Modifier.size(width = Spacing.X8 + Spacing.X6, height = Spacing.X8 + Spacing.X2))
        Column(Modifier.weight(1f)) {
            Text(stringResource(angle.title), style = MaterialTheme.typography.titleSmall)
            val description = when {
                angle.capturedAt != null -> stringResource(R.string.inspection_angle_captured, angle.capturedAt)
                angle.next -> stringResource(R.string.inspection_next_angle)
                else -> stringResource(R.string.inspection_reference_date, referenceDate)
            }
            Text(
                description, style = if (angle.next) MaterialTheme.typography.labelSmall else MaterialTheme.typography.bodySmall,
                color = if (angle.next) colors.primary else AppTheme.extra.muted,
            )
        }
        when {
            angle.capturedAt != null -> IconDisc(Icons.Rounded.Check, Spacing.X6, AppTheme.extra.successLight, AppTheme.extra.success)
            angle.next -> IconDisc(Icons.Rounded.CameraAlt, Spacing.X8, colors.primary, colors.onPrimary)
            else -> Box(Modifier.size(Spacing.X6).border(Spacing.X1 / 3, colors.outline, CircleShape))
        }
    }
}

@Preview(name = "n14b · Задание арендатора", widthDp = 390, heightDp = 936, showBackground = true)
@Composable
private fun InspectionTaskPreview() {
    FixsnapTheme { InspectionTaskScreen(InspectionTaskPreviewData.task(), {}) }
}
