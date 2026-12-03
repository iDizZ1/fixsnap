package com.example.fixsnap.feature.inspection

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.Send
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material3.Icon
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.InspectionChoice
import com.example.fixsnap.ui.components.InspectionInfo
import com.example.fixsnap.ui.components.InspectionLayout
import com.example.fixsnap.ui.components.InspectionSubmit
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.inventoryQuantityString
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun InspectionRequestScreen(
    state: InspectionRequestUiState,
    onAction: (InspectionRequestAction) -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = MaterialTheme.colorScheme
    val selected = state.rooms.filter { it.name in state.selectedRooms }
    InspectionLayout(
        title = stringResource(R.string.inspection_request_title),
        subtitle = stringResource(state.address),
        onBack = { onAction(InspectionRequestAction.Back) },
        modifier = modifier.imePadding(),
        footer = {
            InspectionSubmit(
                stringResource(R.string.inspection_send_request), { onAction(InspectionRequestAction.Send) },
                Icons.AutoMirrored.Rounded.Send, enabled = selected.isNotEmpty(),
                summary = {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text(
                            inventoryQuantityString(R.array.property_room_count, selected.size),
                            style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted,
                        )
                        Text(
                            inventoryQuantityString(R.array.inspection_angle_count, selected.sumOf { it.angles }),
                            style = MaterialTheme.typography.titleSmall,
                        )
                    }
                },
            )
        },
    ) {
        InspectionInfo(stringResource(R.string.inspection_request_hint), icon = Icons.Rounded.CameraAlt, showIconDisc = true)
        Column {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text(stringResource(R.string.inspection_rooms), Modifier.weight(1f), style = MaterialTheme.typography.titleLarge)
                TextButton(onClick = { onAction(InspectionRequestAction.SelectAll) }) {
                    Text(stringResource(R.string.inspection_select_all), style = MaterialTheme.typography.titleSmall)
                }
            }
            Surface(color = colors.surface, shape = MaterialTheme.shapes.medium) {
                Column(Modifier.fillMaxWidth().padding(horizontal = Spacing.X4, vertical = Spacing.X1)) {
                    state.rooms.forEachIndexed { index, room ->
                        RequestRoomRow(room, room.name in state.selectedRooms) { onAction(InspectionRequestAction.ToggleRoom(room.name)) }
                        if (index < state.rooms.lastIndex) {
                            HorizontalDivider(Modifier.padding(start = Spacing.X8 + Spacing.X6), color = AppTheme.extra.fill)
                        }
                    }
                }
            }
        }
        Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text(stringResource(R.string.inspection_deadline), style = MaterialTheme.typography.titleLarge)
                Text(
                    stringResource(R.string.inspection_due_date, state.deadlines[state.selectedDeadline].date),
                    style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted,
                )
            }
            Row(Modifier.fillMaxWidth().selectableGroup(), horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                state.deadlines.forEachIndexed { index, deadline ->
                    InspectionChoice(
                        stringResource(deadline.label), index == state.selectedDeadline,
                        { onAction(InspectionRequestAction.SelectDeadline(index)) },
                        Modifier.weight(1f), outlined = false, height = Spacing.X8 + Spacing.X2,
                        shape = MaterialTheme.shapes.small,
                    )
                }
            }
        }
        Column(verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
            val label = stringResource(R.string.inspection_comment_label)
            Text(label, style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
            OutlinedTextField(
                value = state.comment, onValueChange = { onAction(InspectionRequestAction.EditComment(it)) },
                modifier = Modifier.fillMaxWidth().semantics { contentDescription = label }, minLines = 2,
                textStyle = MaterialTheme.typography.bodyMedium, shape = MaterialTheme.shapes.small,
                colors = OutlinedTextFieldDefaults.colors(unfocusedContainerColor = colors.surface, focusedContainerColor = colors.surface),
            )
        }
    }
}

@Composable
private fun RequestRoomRow(room: InspectionRequestRoom, selected: Boolean, onToggle: () -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = Spacing.X8 + Spacing.X6)
            .toggleable(value = selected, role = Role.Checkbox, onValueChange = { onToggle() })
            .padding(vertical = Spacing.X2),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        PhotoPlaceholder(Modifier.size(Spacing.X8 + Spacing.X2))
        Column(Modifier.weight(1f)) {
            Text(stringResource(room.name), style = MaterialTheme.typography.titleMedium)
            Text(
                inventoryQuantityString(R.array.inspection_angle_count, room.angles),
                style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted,
            )
        }
        val colors = MaterialTheme.colorScheme
        val shape = MaterialTheme.shapes.extraSmall
        Box(
            Modifier.size(Spacing.X5 + Spacing.X1 / 2).clip(shape)
                .background(if (selected) colors.primary else colors.surface)
                .border(Spacing.X1 / 3, if (selected) colors.primary else colors.outline, shape),
            contentAlignment = Alignment.Center,
        ) {
            if (selected) Icon(Icons.Rounded.Check, null, Modifier.size(Spacing.X4), tint = colors.onPrimary)
        }
    }
}

@Preview(name = "n14a · Запрос осмотра", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun InspectionRequestPreview() {
    FixsnapTheme { InspectionRequestScreen(InspectionRequestPreviewData.request(), {}) }
}
