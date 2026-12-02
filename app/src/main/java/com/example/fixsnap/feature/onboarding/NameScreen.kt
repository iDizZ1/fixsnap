package com.example.fixsnap.feature.onboarding

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.ui.components.EntryHeader
import com.example.fixsnap.ui.components.EntryPage
import com.example.fixsnap.ui.components.FieldBox
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.SignatureRow
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun NameScreen(state: NameUiState, onAction: (NameAction) -> Unit, modifier: Modifier = Modifier) {
    EntryPage(modifier, footer = {
        PrimaryButton(stringResource(R.string.onboarding_continue), { onAction(NameAction.Continue) }, Modifier.padding(Dimens.ScreenPadding), enabled = state.firstName.isNotBlank() && state.lastName.isNotBlank())
    }) {
        Column(Modifier.fillMaxWidth().padding(horizontal = Dimens.ScreenPadding)) {
            EntryHeader(stringResource(R.string.onboarding_name_title), { onAction(NameAction.Back) })
            Text(stringResource(R.string.onboarding_name_description), style = MaterialTheme.typography.bodyLarge, color = AppTheme.extra.muted)
            Spacer(Modifier.height(Spacing.X8))
            Text(stringResource(R.string.onboarding_first_label), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
            FieldBox(false, Modifier.fillMaxWidth()) {
                BasicTextField(state.firstName, { onAction(NameAction.FirstName(it)) }, Modifier.fillMaxWidth(), singleLine = true, textStyle = MaterialTheme.typography.titleMedium)
            }
            Spacer(Modifier.height(Spacing.X3))
            Text(stringResource(R.string.onboarding_last_label), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
            FieldBox(true, Modifier.fillMaxWidth()) {
                BasicTextField(state.lastName, { onAction(NameAction.LastName(it)) }, Modifier.fillMaxWidth(), singleLine = true, textStyle = MaterialTheme.typography.titleMedium)
            }
            Spacer(Modifier.height(Spacing.X6))
            Text(stringResource(R.string.onboarding_act_hint), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
            Spacer(Modifier.height(Spacing.X2))
            Column(Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.background, AppShapes.medium).padding(Spacing.X4)) {
                Text(stringResource(R.string.onboarding_signatures), style = MaterialTheme.typography.labelMedium, color = AppTheme.extra.muted)
                Spacer(Modifier.height(Spacing.X3))
                SignatureRow(state.firstName.take(1) + state.lastName.take(1),
                    stringResource(if (state.role == Role.OWNER) R.string.onboarding_signer_owner else R.string.onboarding_signer_tenant, state.firstName, state.lastName),
                    stringResource(R.string.onboarding_signed_sms), MaterialTheme.colorScheme.primary)
            }
            Spacer(Modifier.height(Spacing.X4))
            Text(stringResource(R.string.onboarding_name_hint), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
    }
}

@Preview(name = "n01f", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun NamePreview() {
    FixsnapTheme { NameScreen(NamePreviewData.sample(), {}) }
}
