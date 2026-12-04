package com.example.fixsnap.feature.newproperty

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.NewPropertyHeading
import com.example.fixsnap.ui.components.NewPropertyWizard
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.inventoryDashedBorder
import com.example.fixsnap.ui.components.inventoryQuantityString
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.ButtonShape
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun NewPropertyRoomsScreen(state: NewPropertyRoomsUiState, onAction: (NewPropertyRoomsAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    val selected = state.rooms.count { it.selected }
    NewPropertyWizard(
        2, { onAction(NewPropertyRoomsAction.Close) }, modifier,
        footer = {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(stringResource(R.string.newproperty_room_selected), style = AppText.Text13, color = AppTheme.extra.muted)
                Text(inventoryQuantityString(R.array.property_room_count, selected), style = AppText.Text13Strong)
            }
            PrimaryButton(
                stringResource(R.string.onboarding_next), { onAction(NewPropertyRoomsAction.Next) },
                enabled = selected > 0, height = Dimens.ButtonHeight + Spacing.X1,
            )
        },
    ) {
        NewPropertyHeading(
            stringResource(R.string.newproperty_rooms_heading),
            stringResource(R.string.newproperty_rooms_hint, state.apartmentRooms),
        )
        Spacer(Modifier.height(Spacing.X6))
        Surface(Modifier.fillMaxWidth(), color = colors.surface, shape = MaterialTheme.shapes.large) {
            Column {
                state.rooms.forEachIndexed { index, room ->
                    if (index > 0) HorizontalDivider(
                        Modifier.padding(start = Spacing.X8 + Spacing.X5, end = Spacing.X4),
                        color = colors.surfaceVariant,
                    )
                    RoomRow(room, state.editingRoom == room.id, onAction)
                }
            }
        }
        Spacer(Modifier.height(Spacing.X3))
        Row(
            Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight + Spacing.X1).clip(ButtonShape)
                .inventoryDashedBorder(Spacing.X4).clickable(role = Role.Button) { onAction(NewPropertyRoomsAction.Add) },
            horizontalArrangement = Arrangement.spacedBy(Spacing.X2, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Outlined.Add, null, tint = colors.primary)
            Text(stringResource(R.string.newproperty_custom_room), style = MaterialTheme.typography.labelLarge, color = colors.primary)
        }
        Spacer(Modifier.height(Spacing.X5))
        Text(stringResource(R.string.newproperty_rooms_edit_hint), color = AppTheme.extra.muted, style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun RoomRow(room: NewPropertyRoom, editing: Boolean, onAction: (NewPropertyRoomsAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val name = room.customName
        ?: room.label?.let { stringResource(it) }
        ?: room.number?.let { stringResource(R.string.newproperty_room_number, it) }
        ?: stringResource(R.string.newproperty_custom_room)
    Row(
        Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight + Spacing.X1).padding(start = Spacing.X4, end = Spacing.X1),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        val choice = if (editing) Modifier else Modifier.toggleable(
            value = room.selected,
            role = Role.Checkbox,
            onValueChange = { onAction(NewPropertyRoomsAction.Toggle(room.id)) },
        )
        Row(
            Modifier.weight(1f).heightIn(min = Dimens.ButtonHeight).then(choice),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3), verticalAlignment = Alignment.CenterVertically,
        ) {
            val shape = MaterialTheme.shapes.extraSmall
            Box(
                Modifier.size(Spacing.X5 + Spacing.X1 / 2)
                    .background(if (room.selected) colors.primary else colors.surface, shape)
                    .border(Spacing.X1 / 3, if (room.selected) colors.primary else colors.outline, shape),
                contentAlignment = Alignment.Center,
            ) {
                if (room.selected) Icon(Icons.Outlined.Check, null, Modifier.size(Spacing.X4), tint = colors.onPrimary)
            }
            if (editing) {
                val requester = remember { FocusRequester() }
                if (!LocalInspectionMode.current) LaunchedEffect(requester) { requester.requestFocus() }
                BasicTextField(
                    name, { onAction(NewPropertyRoomsAction.Rename(room.id, it)) },
                    modifier = Modifier.weight(1f).focusRequester(requester),
                    textStyle = MaterialTheme.typography.labelLarge.copy(color = colors.onSurface),
                    cursorBrush = SolidColor(colors.primary), singleLine = true,
                )
            } else {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), itemVerticalAlignment = Alignment.CenterVertically) {
                    Text(
                        name, style = MaterialTheme.typography.labelLarge,
                        color = if (room.selected) colors.onSurface else AppTheme.extra.muted,
                    )
                    if (room.number != null && (room.label != null || room.customName != null)) {
                        Text(stringResource(R.string.newproperty_room_renamed, room.number), style = AppText.Text13, color = AppTheme.extra.muted)
                    }
                }
            }
        }
        IconButton(onClick = {
            onAction(if (editing) NewPropertyRoomsAction.DoneEditing else NewPropertyRoomsAction.Edit(room.id))
        }) {
            Icon(
                if (editing) Icons.Outlined.Check else Icons.Outlined.Edit,
                stringResource(if (editing) R.string.onboarding_next else R.string.room_rename),
                Modifier.size(Spacing.X4),
                tint = if (editing) colors.primary else AppTheme.extra.muted,
            )
        }
    }
}

@Preview(name = "n11b", showBackground = true, widthDp = 390, heightDp = 784)
@Composable
private fun NewPropertyRoomsPreview() {
    FixsnapTheme { NewPropertyRoomsScreen(NewPropertyRoomsPreviewData.Rooms, {}) }
}

@Preview(name = "Переименование комнаты", showBackground = true, widthDp = 390, heightDp = 784)
@Composable
private fun EditingPropertyRoomPreview() {
    FixsnapTheme { NewPropertyRoomsScreen(NewPropertyRoomsPreviewData.Rooms.copy(editingRoom = 4), {}) }
}
