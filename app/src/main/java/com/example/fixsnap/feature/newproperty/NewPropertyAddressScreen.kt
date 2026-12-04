package com.example.fixsnap.feature.newproperty

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Build
import androidx.compose.material.icons.outlined.Image
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Remove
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
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.NewPropertyField
import com.example.fixsnap.ui.components.NewPropertyFieldFrame
import com.example.fixsnap.ui.components.NewPropertyFieldLabel
import com.example.fixsnap.ui.components.NewPropertyHeading
import com.example.fixsnap.ui.components.NewPropertyInfo
import com.example.fixsnap.ui.components.NewPropertyWizard
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.inventoryDashedBorder
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.ButtonShape
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun NewPropertyAddressScreen(state: NewPropertyAddressUiState, onAction: (NewPropertyAddressAction) -> Unit, modifier: Modifier = Modifier) {
    NewPropertyWizard(
        1, { onAction(NewPropertyAddressAction.Close) }, modifier,
        footer = {
            PrimaryButton(
                stringResource(R.string.onboarding_next), { onAction(NewPropertyAddressAction.Next) },
                enabled = state.address.isNotBlank(), height = Dimens.ButtonHeight + Spacing.X1,
            )
        },
    ) {
        NewPropertyHeading(stringResource(R.string.newproperty_address_heading), stringResource(R.string.newproperty_address_hint))
        Spacer(Modifier.height(Spacing.X5))
        NewPropertyField(
            stringResource(R.string.newproperty_address), state.address,
            { onAction(NewPropertyAddressAction.Address(it)) },
            icon = Icons.Outlined.LocationOn, highlighted = state.showSuggestions,
        )
        if (state.showSuggestions && state.suggestions.isNotEmpty()) {
            Spacer(Modifier.height(Spacing.X1))
            AddressSuggestions(state.suggestions) { onAction(NewPropertyAddressAction.Pick(it)) }
        }
        Spacer(Modifier.height(Spacing.X4))
        NewPropertyField(stringResource(R.string.newproperty_city), state.city, { onAction(NewPropertyAddressAction.City(it)) })
        Spacer(Modifier.height(Spacing.X2))
        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X4)) {
            NewPropertyField(
                stringResource(R.string.newproperty_area), state.area,
                { onAction(NewPropertyAddressAction.Area(it)) },
                Modifier.weight(1f), suffix = stringResource(R.string.newproperty_square_metres),
                keyboardType = KeyboardType.Decimal,
            )
            RoomCounter(state.apartmentRooms, Modifier.weight(1f)) { onAction(NewPropertyAddressAction.Rooms(it)) }
        }
        Spacer(Modifier.height(Spacing.X6))
        CoverAction { onAction(NewPropertyAddressAction.AddCover) }
        Spacer(Modifier.height(Spacing.X3))
        NewPropertyInfo(null, stringResource(R.string.newproperty_city_hint), Icons.Outlined.Build, emphasized = true)
    }
}

@Composable
private fun AddressSuggestions(suggestions: List<AddressSuggestion>, onSelect: (AddressSuggestion) -> Unit) {
    val colors = MaterialTheme.colorScheme
    Surface(
        Modifier.fillMaxWidth(), shape = ButtonShape, color = colors.surface,
        border = BorderStroke(Spacing.X1 / 4, colors.outline),
    ) {
        Column {
            suggestions.forEachIndexed { index, suggestion ->
                if (index != 0) HorizontalDivider(Modifier.padding(horizontal = Spacing.X4), color = colors.surfaceVariant)
                Surface(onClick = { onSelect(suggestion) }, color = colors.surface) {
                    Column(Modifier.fillMaxWidth().padding(horizontal = Spacing.X4, vertical = Spacing.X2 + Spacing.X1 / 2)) {
                        Text(
                            suggestion.title, style = MaterialTheme.typography.titleMedium,
                            color = if (suggestion.detail == null) AppTheme.extra.muted else colors.onSurface,
                        )
                        suggestion.detail?.let { Text(it, style = AppText.Text13, color = AppTheme.extra.muted) }
                    }
                }
            }
        }
    }
}

@Composable
private fun RoomCounter(count: Int, modifier: Modifier, onChange: (Int) -> Unit) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
        NewPropertyFieldLabel(stringResource(R.string.newproperty_room_quantity))
        NewPropertyFieldFrame {
            CounterButton(
                increasing = false,
                enabled = count > 1,
                onClick = { onChange(-1) },
            )
            Box(Modifier.weight(1f), contentAlignment = Alignment.Center) {
                Text(count.toString(), style = MaterialTheme.typography.titleLarge)
            }
            CounterButton(
                increasing = true,
                enabled = count < Int.MAX_VALUE,
                onClick = { onChange(1) },
            )
        }
    }
}

@Composable
private fun CounterButton(increasing: Boolean, enabled: Boolean, onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Surface(
        onClick = onClick, enabled = enabled, shape = CircleShape,
        color = if (increasing) colors.primaryContainer else colors.surfaceVariant,
        contentColor = if (increasing) colors.primary else colors.onSurface,
    ) {
        Box(Modifier.size(Spacing.X8), contentAlignment = Alignment.Center) {
            Icon(
                if (increasing) Icons.Outlined.Add else Icons.Outlined.Remove,
                stringResource(if (increasing) R.string.newproperty_room_increase else R.string.newproperty_room_decrease),
                Modifier.size(Spacing.X6),
            )
        }
    }
}

@Composable
private fun CoverAction(onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            NewPropertyFieldLabel(stringResource(R.string.newproperty_cover))
            Text(stringResource(R.string.newproperty_optional), style = AppText.Text13, color = AppTheme.extra.muted)
        }
        val shape = MaterialTheme.shapes.medium
        Row(
            Modifier.fillMaxWidth().heightIn(min = Spacing.X8 * 3).clip(shape)
                .background(colors.surface).inventoryDashedBorder(Spacing.X4)
                .clickable(role = Role.Button, onClick = onClick)
                .padding(horizontal = Spacing.X6, vertical = Spacing.X2),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        ) {
            IconDisc(Icons.Outlined.Image, Spacing.X8 + Spacing.X3, colors.primaryContainer, colors.primary)
            Column(verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                Text(stringResource(R.string.newproperty_add_cover), style = MaterialTheme.typography.titleMedium)
                Text(stringResource(R.string.newproperty_cover_hint), style = AppText.Text13, color = AppTheme.extra.muted)
            }
        }
    }
}

@Preview(name = "n11a", showBackground = true, widthDp = 390, heightDp = 784)
@Composable
private fun NewPropertyAddressPreview() {
    FixsnapTheme { NewPropertyAddressScreen(NewPropertyAddressPreviewData.Address, {}) }
}

@Preview(name = "Адрес выбран", showBackground = true, widthDp = 390, heightDp = 784)
@Composable
private fun PickedPropertyAddressPreview() {
    FixsnapTheme { NewPropertyAddressScreen(NewPropertyAddressPreviewData.Address.copy(showSuggestions = false), {}) }
}
