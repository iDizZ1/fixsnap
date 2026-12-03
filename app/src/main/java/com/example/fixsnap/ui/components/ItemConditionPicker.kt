package com.example.fixsnap.ui.components

import androidx.annotation.StringRes
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.Dp
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ItemCondition
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@StringRes
internal fun ItemCondition.labelResource(): Int = when (this) {
    ItemCondition.EXCELLENT -> R.string.room_condition_excellent
    ItemCondition.GOOD -> R.string.uikit_status_good
    ItemCondition.WORN -> R.string.room_condition_worn
    ItemCondition.DAMAGED -> R.string.room_condition_damaged
    ItemCondition.NOT_WORKING -> R.string.room_condition_not_working
    ItemCondition.MISSING -> R.string.room_condition_missing
}

@Composable
internal fun ItemConditionPicker(
    selected: ItemCondition?,
    options: List<ItemCondition>,
    onSelect: (ItemCondition) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    wrap: Boolean = true,
) {
    if (wrap) {
        FlowRow(
            modifier = modifier.selectableGroup(),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
            verticalArrangement = Arrangement.spacedBy(Spacing.X2),
        ) {
            options.forEach { condition ->
                ConditionOption(condition, condition == selected, enabled) { onSelect(condition) }
            }
        }
    } else {
        Row(
            modifier = modifier.horizontalScroll(rememberScrollState()).selectableGroup(),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
        ) {
            options.forEach { condition ->
                ConditionOption(condition, condition == selected, enabled, Spacing.X3 - Spacing.X1 / 2) { onSelect(condition) }
            }
        }
    }
}

@Composable
private fun ConditionOption(
    condition: ItemCondition,
    selected: Boolean,
    enabled: Boolean,
    horizontalPadding: Dp = Spacing.X3,
    onClick: () -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    val activeColor = when (condition) {
        ItemCondition.EXCELLENT, ItemCondition.GOOD -> AppTheme.extra.success
        ItemCondition.WORN -> AppTheme.extra.warning
        ItemCondition.DAMAGED, ItemCondition.NOT_WORKING, ItemCondition.MISSING -> colors.error
    }
    val outline = if (selected) activeColor else colors.outline
    Box(
        modifier = Modifier.heightIn(min = Spacing.X8 + Spacing.X1).clip(PillShape)
            .background(if (selected) activeColor else colors.surface)
            .border(Spacing.X1 / 4, outline, PillShape)
            .selectable(selected = selected, enabled = enabled, role = Role.RadioButton, onClick = onClick)
            .padding(horizontal = horizontalPadding, vertical = Spacing.X2),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = stringResource(condition.labelResource()),
            style = MaterialTheme.typography.titleSmall,
            color = if (selected) colors.onPrimary else colors.onSurface,
        )
    }
}
