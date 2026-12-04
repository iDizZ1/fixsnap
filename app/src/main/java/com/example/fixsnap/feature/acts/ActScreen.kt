package com.example.fixsnap.feature.acts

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
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AccessTime
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material.icons.rounded.FileDownload
import androidx.compose.material.icons.rounded.IosShare
import androidx.compose.material.icons.rounded.NotificationsNone
import androidx.compose.material.icons.rounded.Sync
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ChangeVerdict
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.ui.components.ActAmountLine
import com.example.fixsnap.ui.components.ActAmountSummary
import com.example.fixsnap.ui.components.ActDownloadButton
import com.example.fixsnap.ui.components.ActSection
import com.example.fixsnap.ui.components.ActStatusChip
import com.example.fixsnap.ui.components.ActToolbar
import com.example.fixsnap.ui.components.Avatar
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.InspectionCard
import com.example.fixsnap.ui.components.InventoryFooter
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.SecondaryButton
import com.example.fixsnap.ui.components.actCurrency
import com.example.fixsnap.ui.components.labelResource
import com.example.fixsnap.ui.components.tint
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun ActScreen(state: ActUiState, onAction: (ActAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            ActToolbar(
                stringResource(state.toolbarTitle), { onAction(ActAction.BACK) },
                Icons.Rounded.FileDownload, stringResource(R.string.act_download_pdf),
                { onAction(ActAction.DOWNLOAD) },
            )
            Column(
                Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding).padding(vertical = Spacing.X1),
                verticalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                ActHeader(state)
                if (state.statistics.isNotEmpty()) Statistics(state.statistics)
                when (val content = state.content) {
                    is ActContent.GardenCheckIn -> Unit
                    is ActContent.ToSign -> {
                        ChangesCard(content.changes, showNote = false)
                        ReturnAmounts(content.amounts, showDeductionTotal = true)
                    }
                    is ActContent.WaitingForOtherParty -> {
                        ReturnAmounts(content.amounts)
                        ChangesCard(content.changes, showNote = true)
                    }
                    is ActContent.SignedReturn -> {
                        ReturnAmounts(content.amounts)
                        Disagreement(content.disagreement)
                        Text(
                            stringResource(R.string.act_evidence_note), Modifier.padding(top = Spacing.X1),
                            style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted,
                        )
                    }
                    is ActContent.SignedCheckIn -> {
                        InspectionCard {
                            ActAmountLine(stringResource(R.string.act_deposit), actCurrency(content.deposit), mutedLabel = true)
                        }
                        Disagreement(content.disagreement)
                    }
                }
                if (state.signatures.isNotEmpty()) {
                    ActSection(stringResource(R.string.act_signatures)) {
                        state.signatures.forEach { PartySignature(it) }
                    }
                }
                if (state.content is ActContent.WaitingForOtherParty) {
                    InspectionCard(color = AppTheme.extra.warningLight) {
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Icon(Icons.Rounded.Sync, null, Modifier.size(Spacing.X5), tint = AppTheme.extra.warning)
                            Text(stringResource(R.string.act_can_revoke), style = AppText.Text13Strong)
                        }
                    }
                }
            }
            ActFooter(state.content, onAction)
        }
    }
}

@Composable
private fun ActHeader(state: ActUiState) {
    Surface(Modifier.fillMaxWidth(), color = MaterialTheme.colorScheme.surface, shape = MaterialTheme.shapes.large) {
        Column(Modifier.padding(horizontal = Spacing.X4, vertical = Spacing.X3)) {
            FlowRow(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalArrangement = Arrangement.spacedBy(Spacing.X1),
                itemVerticalAlignment = Alignment.CenterVertically,
            ) {
                Text(stringResource(R.string.act_number, state.number), style = AppText.Overline, color = AppTheme.extra.muted)
                ActStatusChip(state.status, state.statusLabel?.let { stringResource(it) })
            }
            Text(stringResource(state.title), style = MaterialTheme.typography.headlineMedium)
            Text(stringResource(state.address), Modifier.padding(top = Spacing.X1), style = AppText.Text13, color = AppTheme.extra.muted)
            if (state.checkInReference != null) {
                Text(stringResource(state.checkInReference), style = AppText.Text13, color = AppTheme.extra.muted)
            }
            if (state.fingerprint != null) {
                Row(
                    Modifier.padding(top = Spacing.X2),
                    horizontalArrangement = Arrangement.spacedBy(Spacing.X1),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(Icons.Rounded.VerifiedUser, null, Modifier.size(Spacing.X4), tint = AppTheme.extra.success)
                    Text(stringResource(state.fingerprint), style = AppText.Text13Strong, color = AppTheme.extra.success)
                }
            }
        }
    }
}

@Composable
private fun Statistics(statistics: List<ActStatistic>) {
    val colors = MaterialTheme.colorScheme
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        statistics.forEach { statistic ->
            Surface(Modifier.weight(1f), color = colors.surface, shape = MaterialTheme.shapes.medium) {
                Column(Modifier.padding(Spacing.X3)) {
                    Text(
                        statistic.count.toString(), style = MaterialTheme.typography.headlineLarge,
                        color = if (statistic.highlighted) colors.error else colors.onSurface,
                    )
                    Text(stringResource(statistic.label), style = AppText.Text13, color = AppTheme.extra.muted)
                }
            }
        }
    }
}

@Composable
private fun ReturnAmounts(amounts: ActAmounts, showDeductionTotal: Boolean = false) {
    val disputed = amounts.disputed?.let { stringResource(R.string.act_disputed_amount, actCurrency(it)) }
    ActAmountSummary(
        amounts.deposit, amounts.deduction, amounts.refund,
        note = if (showDeductionTotal) stringResource(R.string.act_owner_amounts) else disputed,
        showDeductionTotal = showDeductionTotal,
    )
}

@Composable
private fun ChangesCard(changes: List<ActChange>, showNote: Boolean) {
    InspectionCard {
        Text(stringResource(R.string.act_changes_title), style = MaterialTheme.typography.titleMedium)
        changes.forEach { change ->
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(Modifier.size(Spacing.X2).background(change.verdict.tint(), CircleShape))
                FlowRow(Modifier.weight(1f), horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                    Text(stringResource(change.title), style = MaterialTheme.typography.bodyMedium)
                    val verdict = if (change.verdict == ChangeVerdict.FIXED_EARLIER) R.string.act_fixed else change.verdict.labelResource()
                    Text(stringResource(verdict), style = AppText.Text13, color = AppTheme.extra.muted)
                }
                Text(
                    change.deduction?.let { actCurrency(it) } ?: stringResource(R.string.compare_amount_none),
                    style = MaterialTheme.typography.titleMedium,
                )
            }
        }
        if (showNote) {
            Text(
                stringResource(R.string.act_owner_amounts), Modifier.padding(top = Spacing.X1),
                style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted,
            )
        }
    }
}

@Composable
private fun PartySignature(party: ActSignature) {
    val colors = MaterialTheme.colorScheme
    Surface(
        Modifier.fillMaxWidth(), color = colors.surface, shape = MaterialTheme.shapes.medium,
        border = if (party.isCurrentUser) BorderStroke(Spacing.X1 / 3, colors.primary) else null,
    ) {
        Row(
            Modifier.heightIn(min = Spacing.X8 * 2).padding(horizontal = Spacing.X3, vertical = Spacing.X2),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Avatar(stringResource(party.initials), size = Spacing.X8, backgroundColor = party.role.avatarColor())
            Column(Modifier.weight(1f)) {
                Text(stringResource(party.name), style = MaterialTheme.typography.titleMedium)
                Text(stringResource(party.detail), style = AppText.Text13, color = AppTheme.extra.muted)
            }
            when {
                party.signed -> IconDisc(Icons.Rounded.Check, Dimens.ChipHeight, AppTheme.extra.successLight, AppTheme.extra.success)
                party.isCurrentUser -> Icon(Icons.Rounded.Edit, null, Modifier.size(Spacing.X5), tint = colors.primary)
                else -> IconDisc(Icons.Rounded.AccessTime, Dimens.ChipHeight, AppTheme.extra.warningLight, AppTheme.extra.warning)
            }
        }
    }
}

@Composable
private fun Role.avatarColor() = if (this == Role.OWNER) MaterialTheme.colorScheme.primary else AppTheme.extra.ai

@Composable
private fun Disagreement(item: ActDisagreement) {
    val colors = MaterialTheme.colorScheme
    ActSection(stringResource(R.string.act_disagreements, 1)) {
        InspectionCard {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X3), verticalAlignment = Alignment.CenterVertically) {
                PhotoPlaceholder(Modifier.size(width = Spacing.X8 * 2, height = Spacing.X8 + Spacing.X5))
                Column(Modifier.weight(1f)) {
                    Text(stringResource(item.title), style = MaterialTheme.typography.titleMedium)
                    Text(stringResource(item.detail), style = AppText.Text13, color = AppTheme.extra.muted)
                }
            }
            item.positions.forEach { position ->
                val role = position.role
                val initials = position.initials
                InspectionCard(color = if (role == null) AppTheme.extra.aiLight else colors.background) {
                    Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                        if (role != null && initials != null) {
                            Avatar(stringResource(initials), size = Spacing.X5, backgroundColor = role.avatarColor())
                        } else {
                            Icon(Icons.Rounded.AutoAwesome, null, Modifier.size(Spacing.X4), tint = AppTheme.extra.ai)
                        }
                        Text(
                            stringResource(position.title), style = MaterialTheme.typography.titleSmall,
                            color = if (role == null) AppTheme.extra.ai else colors.onSurface,
                        )
                    }
                    Text(stringResource(position.detail), style = AppText.Text13)
                }
            }
        }
    }
}

@Composable
private fun ActFooter(content: ActContent, onAction: (ActAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    InventoryFooter(hint = null) {
        Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X4)) {
                when (content) {
                    is ActContent.GardenCheckIn -> if (content.signed) {
                        ActDownloadButton({ onAction(ActAction.DOWNLOAD) }, Modifier.weight(1f))
                        SecondaryButton(stringResource(R.string.property_share), { onAction(ActAction.SHARE) }, Modifier.weight(1f), icon = Icons.Rounded.IosShare)
                    }
                    is ActContent.ToSign -> {
                        SecondaryButton(stringResource(R.string.item_dispute), { onAction(ActAction.DISPUTE) }, Modifier.weight(1f))
                        SecondaryButton(stringResource(R.string.act_pdf), { onAction(ActAction.DOWNLOAD) }, Modifier.weight(1f), icon = Icons.Rounded.FileDownload)
                    }
                    is ActContent.WaitingForOtherParty -> {
                        SecondaryButton(stringResource(R.string.act_pdf), { onAction(ActAction.DOWNLOAD) }, Modifier.weight(1f), icon = Icons.Rounded.FileDownload)
                        SecondaryButton(stringResource(R.string.act_remind), { onAction(ActAction.REMIND) }, Modifier.weight(1f), icon = Icons.Rounded.NotificationsNone)
                    }
                    is ActContent.SignedReturn, is ActContent.SignedCheckIn -> {
                        ActDownloadButton({ onAction(ActAction.DOWNLOAD) }, Modifier.weight(1f))
                        SecondaryButton(stringResource(R.string.property_share), { onAction(ActAction.SHARE) }, Modifier.weight(1f), icon = Icons.Rounded.IosShare)
                    }
                }
            }
            when (content) {
                is ActContent.GardenCheckIn -> if (!content.signed) {
                    PrimaryButton(stringResource(R.string.act_sign_sms), { onAction(ActAction.SIGN) }, icon = Icons.Rounded.VerifiedUser)
                }
                is ActContent.ToSign -> PrimaryButton(stringResource(R.string.act_sign_sms), { onAction(ActAction.SIGN) }, icon = Icons.Rounded.VerifiedUser)
                is ActContent.WaitingForOtherParty -> PrimaryButton(
                    stringResource(R.string.act_revoke), { onAction(ActAction.REVOKE) },
                    height = Dimens.ButtonHeight, containerColor = colors.errorContainer, contentColor = colors.error,
                )
                is ActContent.SignedReturn, is ActContent.SignedCheckIn -> Unit
            }
        }
    }
}

@Preview(name = "Заселение на Садовой", widthDp = 390, showBackground = true)
@Composable
private fun GardenCheckInPreview() {
    FixsnapTheme { ActScreen(ActPreviewData.gardenCheckIn(false), {}) }
}

@Preview(name = "Заселение на Садовой подписано", widthDp = 390, showBackground = true)
@Composable
private fun GardenSignedPreview() {
    FixsnapTheme { ActScreen(ActPreviewData.gardenCheckIn(true), {}) }
}

@Preview(name = "09", widthDp = 390, heightDp = 844, showBackground = true)
@Composable
private fun ActToSignPreview() {
    FixsnapTheme { ActScreen(ActPreviewData.ToSign, {}) }
}

@Preview(name = "n09b", widthDp = 390, heightDp = 900, showBackground = true)
@Composable
private fun ActWaitingPreview() {
    FixsnapTheme { ActScreen(ActPreviewData.WaitingForOtherParty, {}) }
}

@Preview(name = "n09c", widthDp = 390, heightDp = 900, showBackground = true)
@Composable
private fun ActSignedReturnPreview() {
    FixsnapTheme { ActScreen(ActPreviewData.SignedReturn, {}) }
}

@Preview(name = "n09d", widthDp = 390, heightDp = 840, showBackground = true)
@Composable
private fun ActSignedCheckInPreview() {
    FixsnapTheme { ActScreen(ActPreviewData.SignedCheckIn, {}) }
}

@Preview(name = "Акт заселения из списка", widthDp = 390, heightDp = 840, showBackground = true)
@Composable
private fun ActCheckInWithDisagreementsPreview() {
    FixsnapTheme { ActScreen(ActPreviewData.CheckInWithDisagreements, {}) }
}
