package com.example.fixsnap.feature.assistant

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.KeyboardArrowDown
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.RadioButtonDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.AssistantHeader
import com.example.fixsnap.ui.components.InventoryFooter
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing
import com.example.fixsnap.domain.model.Role as ContractRole

@Composable
fun AiPickItemScreen(state: AiPickItemUiState, onAction: (AiPickItemAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            AssistantHeader(stringResource(R.string.assistant_new), onBack = { onAction(AiPickItemAction.Back) })
            Column(
                modifier = Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding).padding(top = Spacing.X4, bottom = Spacing.X6),
                verticalArrangement = Arrangement.spacedBy(Spacing.X5),
            ) {
                Column(verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                    Text(stringResource(R.string.assistant_pick_title), style = MaterialTheme.typography.headlineMedium)
                    Text(stringResource(R.string.assistant_pick_hint), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
                }
                Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                    FieldTitle(stringResource(R.string.assistant_property))
                    PickProperty(state, onAction)
                }
                Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                    FieldTitle(stringResource(R.string.assistant_room))
                    FlowRow(
                        Modifier.fillMaxWidth().selectableGroup(),
                        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
                        verticalArrangement = Arrangement.spacedBy(Spacing.X2),
                    ) {
                        state.property.rooms.forEachIndexed { index, room ->
                            val active = index == state.selectedRoom
                            Text(
                                stringResource(room.name),
                                modifier = Modifier.clip(PillShape).background(if (active) colors.onSurface else colors.surface)
                                    .selectable(active, role = Role.RadioButton, onClick = { onAction(AiPickItemAction.SelectRoom(index)) })
                                    .padding(horizontal = Spacing.X3, vertical = Spacing.X2),
                                style = AppText.Text13Strong,
                                color = if (active) colors.onPrimary else colors.onSurface,
                            )
                        }
                    }
                }
                Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                    FieldTitle(stringResource(R.string.assistant_item))
                    Surface(shape = MaterialTheme.shapes.medium, color = colors.surface) {
                        Column(Modifier.fillMaxWidth().selectableGroup()) {
                            state.room.items.forEachIndexed { index, item ->
                                PickItem(item, selected = index == state.selectedItem) { onAction(AiPickItemAction.SelectItem(index)) }
                                if (index < state.room.items.lastIndex) {
                                    HorizontalDivider(Modifier.padding(start = Dimens.ButtonHeight, end = Spacing.X4), color = AppTheme.extra.fill)
                                }
                            }
                        }
                    }
                }
            }
            InventoryFooter(hint = null) {
                PrimaryButton(
                    stringResource(R.string.assistant_capture), onClick = { onAction(AiPickItemAction.TakePhoto) },
                    enabled = state.selectedItem != null, containerColor = AppTheme.extra.ai, icon = Icons.Rounded.CameraAlt,
                )
            }
        }
    }
}

@Composable
private fun FieldTitle(text: String) {
    Text(text, style = AppText.Text13Strong, color = AppTheme.extra.muted)
}

@Composable
private fun PickProperty(state: AiPickItemUiState, onAction: (AiPickItemAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    Box {
        Surface(
            onClick = { onAction(AiPickItemAction.TogglePropertyMenu) },
            color = colors.surface, shape = MaterialTheme.shapes.medium,
            border = BorderStroke(Spacing.X1 / 2, colors.primary),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Row(
                modifier = Modifier.padding(horizontal = Spacing.X3, vertical = Spacing.X2),
                horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                PhotoPlaceholder(Modifier.size(Spacing.X8 + Spacing.X3))
                Column(Modifier.weight(1f)) {
                    Text(stringResource(state.property.address), style = MaterialTheme.typography.titleMedium)
                    Text(
                        stringResource(if (state.property.role == ContractRole.TENANT) R.string.assistant_tenant else R.string.property_owner_you),
                        style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted,
                    )
                }
                Icon(Icons.Rounded.KeyboardArrowDown, null, tint = AppTheme.extra.muted)
            }
        }
        DropdownMenu(expanded = state.propertyMenuOpen, onDismissRequest = { onAction(AiPickItemAction.ClosePropertyMenu) }) {
            state.properties.forEachIndexed { index, property ->
                DropdownMenuItem(
                    text = { Text(stringResource(property.address)) },
                    onClick = { onAction(AiPickItemAction.SelectProperty(index)) },
                )
            }
        }
    }
}

@Composable
private fun PickItem(item: AiPickItem, selected: Boolean, onSelect: () -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeightLarge)
            .selectable(selected, role = Role.RadioButton, onClick = onSelect)
            .padding(horizontal = Spacing.X3, vertical = Spacing.X2),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        RadioButton(
            selected = selected,
            onClick = null,
            colors = RadioButtonDefaults.colors(unselectedColor = AppTheme.extra.subtle),
        )
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
            Text(stringResource(item.name), style = MaterialTheme.typography.titleMedium)
            Text(stringResource(item.detail), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
        if (item.note != null) {
            StatusChip(
                stringResource(item.note), modifier = Modifier.heightIn(max = Spacing.X5), style = StatusChipStyle.WORN,
            )
        }
    }
}

@Preview(name = "n07a · Выбор предмета", widthDp = 390, heightDp = 856, showBackground = true)
@Composable
private fun AiPickItemPreview() {
    FixsnapTheme { AiPickItemScreen(AiPickItemPreviewData.Pick, {}) }
}
