package com.example.fixsnap.feature.newproperty

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AccessTime
import androidx.compose.material.icons.outlined.CalendarToday
import androidx.compose.material.icons.outlined.PersonAddAlt
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.NewPropertyField
import com.example.fixsnap.ui.components.NewPropertyHeading
import com.example.fixsnap.ui.components.NewPropertyInfo
import com.example.fixsnap.ui.components.NewPropertyWizard
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun NewPropertyContractScreen(state: NewPropertyContractUiState, onAction: (NewPropertyContractAction) -> Unit, modifier: Modifier = Modifier) {
    NewPropertyWizard(
        3, { onAction(NewPropertyContractAction.Close) }, modifier,
        footer = {
            PrimaryButton(
                stringResource(R.string.newproperty_create), { onAction(NewPropertyContractAction.Create) },
                height = Dimens.ButtonHeight + Spacing.X1, icon = Icons.Outlined.PersonAddAlt,
            )
        },
    ) {
        NewPropertyHeading(stringResource(R.string.newproperty_contract_heading), stringResource(R.string.newproperty_contract_hint))
        Spacer(Modifier.height(Spacing.X6 + Spacing.X1))
        if (!state.fillLater) {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X4)) {
                NewPropertyField(
                    stringResource(R.string.newproperty_move_in), state.checkIn,
                    { onAction(NewPropertyContractAction.CheckIn(it)) },
                    Modifier.weight(1f), icon = Icons.Outlined.CalendarToday,
                )
                NewPropertyField(
                    stringResource(R.string.newproperty_move_out), state.checkOut,
                    { onAction(NewPropertyContractAction.CheckOut(it)) },
                    Modifier.weight(1f), icon = Icons.Outlined.CalendarToday,
                )
            }
            Spacer(Modifier.height(Spacing.X3))
            NewPropertyField(
                stringResource(R.string.newproperty_deposit), state.deposit,
                { onAction(NewPropertyContractAction.Deposit(it)) },
                suffix = stringResource(R.string.compare_ruble), keyboardType = KeyboardType.Number,
            )
            Text(
                stringResource(R.string.newproperty_deposit_hint),
                Modifier.padding(start = Spacing.X1 / 2, top = Spacing.X1 * 2),
                style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted,
            )
            state.inspectionStart?.let { date ->
                Spacer(Modifier.height(Spacing.X4))
                NewPropertyInfo(
                    stringResource(R.string.newproperty_checkout),
                    stringResource(R.string.newproperty_checkout_hint, date),
                    Icons.Outlined.AccessTime, emphasized = false,
                )
            }
            Spacer(Modifier.height(Spacing.X3))
        }
        FillContractLater(state.fillLater) { onAction(NewPropertyContractAction.FillLater(it)) }
    }
}

@Composable
private fun FillContractLater(checked: Boolean, onCheckedChange: (Boolean) -> Unit) {
    val colors = MaterialTheme.colorScheme
    Surface(Modifier.fillMaxWidth(), color = colors.surface, shape = MaterialTheme.shapes.medium) {
        Row(
            Modifier.padding(horizontal = Spacing.X4, vertical = Spacing.X2),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3), verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                Text(stringResource(R.string.newproperty_contract_later), style = MaterialTheme.typography.titleMedium)
                Text(stringResource(R.string.newproperty_contract_later_hint), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
            }
            Switch(
                checked = checked, onCheckedChange = onCheckedChange,
                colors = SwitchDefaults.colors(
                    uncheckedTrackColor = colors.outline, uncheckedBorderColor = colors.outline, uncheckedThumbColor = colors.surface,
                ),
            )
        }
    }
}

@Preview(name = "n11c", showBackground = true, widthDp = 390, heightDp = 784)
@Composable
private fun NewPropertyContractPreview() {
    FixsnapTheme { NewPropertyContractScreen(NewPropertyContractPreviewData.Contract, {}) }
}

@Preview(name = "Заполнить договор позже", showBackground = true, widthDp = 390, heightDp = 784)
@Composable
private fun DeferredPropertyContractPreview() {
    FixsnapTheme { NewPropertyContractScreen(NewPropertyContractPreviewData.Later, {}) }
}
