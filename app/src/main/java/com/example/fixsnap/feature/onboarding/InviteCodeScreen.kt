package com.example.fixsnap.feature.onboarding

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AccessTime
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.NumberPad
import com.example.fixsnap.ui.components.CodeCells
import com.example.fixsnap.ui.components.EntryHeader
import com.example.fixsnap.ui.components.EntryPage
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.SecondaryButton
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun InviteCodeScreen(state: InviteCodeUiState, onAction: (InviteCodeAction) -> Unit, modifier: Modifier = Modifier) {
    EntryPage(modifier, footer = {
        if (!state.expired) NumberPad { onAction(InviteCodeAction.Key(it)) }
    }) {
        Column(Modifier.fillMaxWidth().padding(horizontal = Dimens.ScreenPadding)) {
            EntryHeader(stringResource(R.string.onboarding_invite_title), { onAction(InviteCodeAction.Back) })
            Text(stringResource(R.string.onboarding_invite_description), style = MaterialTheme.typography.bodyLarge, color = AppTheme.extra.muted)
            Spacer(Modifier.height(Spacing.X8))
            CodeCells(state.code, expired = state.expired || state.invalid)
            Spacer(Modifier.height(Spacing.X6))
            if (state.invalid) Text(stringResource(R.string.onboarding_invalid_invite), color = MaterialTheme.colorScheme.error)
            if (state.expired) {
                Column(Modifier.fillMaxWidth().background(AppTheme.extra.dangerLight, AppShapes.medium).padding(Spacing.X4)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X3)) {
                        IconDisc(Icons.Rounded.AccessTime, Spacing.X8, MaterialTheme.colorScheme.surface, MaterialTheme.colorScheme.error)
                        Column {
                            Text(stringResource(R.string.error_invite_expired_title), style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.error)
                            Text(stringResource(R.string.onboarding_expired_until), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
                        }
                    }
                    Spacer(Modifier.height(Spacing.X5))
                    Text(stringResource(R.string.onboarding_expired_help), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.error)
                    Spacer(Modifier.height(Spacing.X6))
                }
                Spacer(Modifier.height(Spacing.X6))
                PrimaryButton(stringResource(if (state.requested) R.string.onboarding_invite_requested else R.string.onboarding_request_invite), { onAction(InviteCodeAction.RequestNew) }, icon = Icons.Rounded.Refresh, enabled = !state.requested)
                Spacer(Modifier.height(Spacing.X2))
                SecondaryButton(stringResource(R.string.onboarding_other_code), { onAction(InviteCodeAction.EnterOther) }, Modifier.fillMaxWidth())
            }
        }
    }
}

@Preview(name = "Ввод приглашения", showBackground = true, widthDp = 390)
@Composable
private fun InviteEntryPreview() {
    FixsnapTheme { InviteCodeScreen(InviteCodeUiState("", expired = false), {}) }
}

@Preview(name = "Неверный код приглашения", showBackground = true, widthDp = 390)
@Composable
private fun InvalidInvitePreview() {
    FixsnapTheme { InviteCodeScreen(InviteCodeUiState("111111", expired = false, invalid = true), {}) }
}

@Preview(name = "Запрошено новое приглашение", showBackground = true, widthDp = 390)
@Composable
private fun RequestedInvitePreview() {
    FixsnapTheme { InviteCodeScreen(InviteCodePreviewData.sample().copy(requested = true), {}) }
}

@Preview(name = "n01g", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun InviteCodePreview() {
    FixsnapTheme { InviteCodeScreen(InviteCodePreviewData.sample(), {}) }
}
