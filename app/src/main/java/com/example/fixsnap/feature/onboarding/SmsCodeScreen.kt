package com.example.fixsnap.feature.onboarding

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AccessTime
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.CodeCells
import com.example.fixsnap.ui.components.EntryHeader
import com.example.fixsnap.ui.components.EntryPage
import com.example.fixsnap.ui.components.NumberPad
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun SmsCodeScreen(state: SmsCodeUiState, onAction: (SmsCodeAction) -> Unit, modifier: Modifier = Modifier) {
    EntryPage(modifier, footer = {
        NumberPad { onAction(SmsCodeAction.Key(it)) }
    }) {
        Column(Modifier.fillMaxWidth().padding(horizontal = Dimens.ScreenPadding)) {
            EntryHeader(stringResource(R.string.onboarding_sms_title), { onAction(SmsCodeAction.Back) })
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                Text(state.recipient, style = MaterialTheme.typography.bodyLarge, color = AppTheme.extra.muted)
                Text(stringResource(R.string.onboarding_change), Modifier.clickable { onAction(SmsCodeAction.EditPhone) }, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
            }
            Spacer(Modifier.height(Spacing.X8))
            CodeCells(state.code, expired = false)
            state.error?.let { error ->
                Spacer(Modifier.height(Spacing.X2))
                Text(error, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
            }
            Spacer(Modifier.height(Spacing.X6))
            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                    Icon(Icons.Rounded.AccessTime, null, Modifier.size(Spacing.X4), tint = AppTheme.extra.muted)
                    Text(stringResource(R.string.onboarding_resend), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
                }
                Spacer(Modifier.height(Spacing.X6))
                Text(stringResource(R.string.onboarding_sms_help), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
            }
        }
    }
}

@Preview(name = "n01e", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun SmsCodePreview() {
    FixsnapTheme { SmsCodeScreen(SmsCodePreviewData.sample(), {}) }
}
