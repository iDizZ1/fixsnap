package com.example.fixsnap.feature.acts

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material.icons.rounded.WarningAmber
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.ActAmountLine
import com.example.fixsnap.ui.components.ActAmountSummary
import com.example.fixsnap.ui.components.ActConsent
import com.example.fixsnap.ui.components.ActToolbar
import com.example.fixsnap.ui.components.CodeCells
import com.example.fixsnap.ui.components.EvidenceSheet
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.InspectionCard
import com.example.fixsnap.ui.components.NumberPad
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.actCurrency
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun SignConfirmScreen(
    state: SignConfirmUiState,
    onAction: (SignConfirmAction) -> Unit,
    modifier: Modifier = Modifier,
) {
    when (state) {
        is SignConfirmUiState.Confirmation -> ConfirmationSheet(state, onAction, modifier)
        is SignConfirmUiState.Code -> CodeEntry(state, onAction, modifier)
    }
}

@Composable
private fun ConfirmationSheet(
    state: SignConfirmUiState.Confirmation,
    onAction: (SignConfirmAction) -> Unit,
    modifier: Modifier,
) {
    val colors = MaterialTheme.colorScheme
    val title = stringResource(if (state.amounts == null) R.string.act_sign_checkin_question else R.string.act_sign_confirm_question)
    val close = { onAction(SignConfirmAction.Back) }
    Box(modifier.fillMaxSize()) {
        ActScreen(state.act, {}, Modifier.clearAndSetSemantics {})
        Box(
            Modifier.matchParentSize().background(colors.scrim.copy(alpha = 0.52f))
                .clickable(onClick = close).clearAndSetSemantics {},
        )
        EvidenceSheet(title, Modifier.align(Alignment.BottomCenter)) {
            Column(
                Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(Spacing.X2),
            ) {
                IconDisc(Icons.Rounded.VerifiedUser, Dimens.ButtonHeightLarge, colors.primaryContainer, colors.primary)
                Text(title, style = MaterialTheme.typography.headlineMedium, textAlign = TextAlign.Center)
                Text(
                    stringResource(R.string.act_sign_confirm_hint),
                    style = MaterialTheme.typography.bodyLarge, color = AppTheme.extra.muted, textAlign = TextAlign.Center,
                )
                state.amounts?.let { amounts ->
                    ActAmountSummary(
                        amounts.deposit, amounts.deduction, amounts.refund,
                        sheet = true, note = stringResource(R.string.act_owner_amounts), showDeductionTotal = true,
                    )
                }
                PrimaryButton(
                    stringResource(R.string.act_sign_request_code), { onAction(SignConfirmAction.RequestCode) },
                    icon = Icons.Rounded.VerifiedUser,
                )
                TextButton(onClick = close) {
                    Text(stringResource(R.string.dialog_cancel), style = MaterialTheme.typography.labelLarge)
                }
            }
        }
    }
}

@Composable
private fun CodeEntry(
    state: SignConfirmUiState.Code,
    onAction: (SignConfirmAction) -> Unit,
    modifier: Modifier,
) {
    val colors = MaterialTheme.colorScheme
    val typography = MaterialTheme.typography
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            ActToolbar(stringResource(R.string.act_sign_title), { onAction(SignConfirmAction.Back) })
            Column(
                Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding, vertical = Spacing.X2),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                InspectionCard {
                    Text(stringResource(if (state.amounts == null) R.string.acts_checkin_garden else R.string.acts_return_number), style = AppText.Text13Strong, color = AppTheme.extra.muted)
                    state.amounts?.let { amounts ->
                        ActAmountLine(stringResource(R.string.act_refund), actCurrency(amounts.refund), prominent = true)
                        Text(
                            stringResource(R.string.act_sign_deposit_summary, actCurrency(amounts.deposit), actCurrency(amounts.deduction)),
                            style = AppText.Text13, color = AppTheme.extra.muted,
                        )
                    }
                }
                ActConsent(state.accepted) { onAction(SignConfirmAction.ToggleAccepted) }
                Spacer(Modifier.height(Spacing.X1))
                Text(
                    stringResource(R.string.act_sign_sent, state.maskedPhone),
                    style = typography.bodyLarge, color = AppTheme.extra.muted, textAlign = TextAlign.Center,
                )
                CodeCells(state.digits, expired = state.invalid)
                if (state.invalid) {
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Icon(Icons.Rounded.WarningAmber, null, Modifier.size(Spacing.X4), tint = colors.error)
                        Text(stringResource(R.string.act_sign_invalid, state.attemptsLeft), style = AppText.Text13Strong, color = colors.error)
                    }
                }
                Text(
                    stringResource(R.string.act_sign_resend_time, state.resendTime),
                    Modifier.padding(top = Spacing.X2), style = AppText.Text13, color = AppTheme.extra.muted,
                    textAlign = TextAlign.Center,
                )
                Text(
                    stringResource(R.string.act_sign_revoke_hint), style = typography.labelSmall,
                    color = AppTheme.extra.muted, textAlign = TextAlign.Center,
                )
            }
            Column(Modifier.background(colors.outline)) {
                NumberPad { if (state.accepted) onAction(SignConfirmAction.Key(it)) }
                Spacer(Modifier.height(Spacing.X8 + Spacing.X4))
            }
        }
    }
}

@Preview(name = "n15e", widthDp = 390, heightDp = 784, showBackground = true)
@Composable
private fun InvalidSignatureCodePreview() {
    FixsnapTheme { SignConfirmScreen(SignConfirmPreviewData.InvalidCode, {}) }
}

@Preview(name = "n15f", widthDp = 390, heightDp = 784, showBackground = true)
@Composable
private fun SignatureConfirmationPreview() {
    FixsnapTheme { SignConfirmScreen(SignConfirmPreviewData.Confirmation, {}) }
}
