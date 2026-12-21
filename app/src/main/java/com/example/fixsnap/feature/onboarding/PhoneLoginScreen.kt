package com.example.fixsnap.feature.onboarding

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CheckBox
import androidx.compose.material.icons.rounded.CheckBoxOutlineBlank
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.EntryHeader
import com.example.fixsnap.ui.components.EntryPage
import com.example.fixsnap.ui.components.FieldBox
import com.example.fixsnap.ui.components.NumberPad
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun PhoneLoginScreen(state: PhoneLoginUiState, onAction: (PhoneLoginAction) -> Unit, modifier: Modifier = Modifier) {
    EntryPage(modifier, footer = {
        NumberPad { onAction(PhoneLoginAction.Key(it)) }
    }) {
        Column(Modifier.fillMaxWidth().padding(horizontal = Dimens.ScreenPadding)) {
            EntryHeader(stringResource(R.string.onboarding_phone_title), { onAction(PhoneLoginAction.Back) })
            Text(stringResource(R.string.onboarding_phone_description), style = MaterialTheme.typography.bodyLarge, color = AppTheme.extra.muted)
            Spacer(Modifier.height(Spacing.X8))
            Text(stringResource(R.string.onboarding_phone_label), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                FieldBox(false, Modifier.width(Dimens.TabBarHeight).background(MaterialTheme.colorScheme.background, AppShapes.small)) {
                    Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                        Text(stringResource(R.string.onboarding_prefix), style = MaterialTheme.typography.titleLarge)
                    }
                }
                FieldBox(true, Modifier.weight(1f)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(state.phone, style = MaterialTheme.typography.titleLarge)
                        Spacer(Modifier.width(Spacing.X1 / 2).height(Spacing.X6).background(MaterialTheme.colorScheme.primary))
                    }
                }
            }
            Spacer(Modifier.height(Spacing.X5))
            state.error?.let { error ->
                Text(error, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                Spacer(Modifier.height(Spacing.X2))
            }
            Row(Modifier.clickable { onAction(PhoneLoginAction.ToggleConsent) }, horizontalArrangement = Arrangement.spacedBy(Spacing.X3)) {
                Icon(if (state.consent) Icons.Rounded.CheckBox else Icons.Rounded.CheckBoxOutlineBlank, null, tint = MaterialTheme.colorScheme.primary)
                Text(stringResource(R.string.onboarding_consent), style = MaterialTheme.typography.bodyMedium)
            }
            Spacer(Modifier.height(Spacing.X6))
            PrimaryButton(stringResource(if (state.loading) R.string.onboarding_loading else R.string.onboarding_send_code), { onAction(PhoneLoginAction.GetCode) }, enabled = state.consent && state.phone.count(Char::isDigit) == 10 && !state.loading)
        }
    }
}

@Preview(name = "n01d", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun PhoneLoginPreview() {
    FixsnapTheme { PhoneLoginScreen(PhoneLoginPreviewData.sample(), {}) }
}
