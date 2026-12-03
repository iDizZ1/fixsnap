package com.example.fixsnap.feature.item

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowLeft
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.IosShare
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ItemCondition
import com.example.fixsnap.domain.model.ReviewStatus
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.ui.components.Avatar
import com.example.fixsnap.ui.components.EvidenceActionRow
import com.example.fixsnap.ui.components.EvidenceThumbnail
import com.example.fixsnap.ui.components.ItemConditionPicker
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.components.TimestampBadge
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun ItemScreen(state: ItemUiState, onAction: (ItemAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    val ownerDispute = state.role == Role.OWNER && (state.reviewStatus == ReviewStatus.DISPUTED)
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            ItemHeader(state, onAction)
            Column(
                modifier = Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding).padding(bottom = Spacing.X3),
                verticalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                ItemPhoto(state, showCounter = !ownerDispute) { onAction(ItemAction.NextPhoto) }
                ItemConditionSection(state, wrap = ownerDispute) { onAction(ItemAction.SelectCondition(it)) }
                if (state.description != null) {
                    ItemDescription(stringResource(state.description), state.suggestedByAi)
                }
                if (ownerDispute && state.dispute != null) {
                    ItemDisputeNote(state.dispute)
                } else if (state.log.isNotEmpty()) {
                    val onReply = if (state.signed) null else ({ onAction(ItemAction.Reply) })
                    ItemLog(state, onReply)
                }
            }
            ItemFooter(state, ownerDispute, onAction)
        }
    }
}

@Composable
private fun ItemHeader(state: ItemUiState, onAction: (ItemAction) -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconButton(onClick = { onAction(ItemAction.Back) }) {
            Icon(Icons.AutoMirrored.Rounded.KeyboardArrowLeft, stringResource(R.string.onboarding_back))
        }
        Column(
            Modifier.weight(1f).padding(vertical = Spacing.X2),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(stringResource(state.name), style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
            if (state.subtitle != null) {
                Text(stringResource(state.subtitle), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted, textAlign = TextAlign.Center)
            }
        }
        IconButton(onClick = { onAction(ItemAction.Share) }) {
            Icon(Icons.Rounded.IosShare, stringResource(R.string.property_share), modifier = Modifier.size(Spacing.X5))
        }
    }
}

@Composable
private fun ItemPhoto(state: ItemUiState, showCounter: Boolean, onNext: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val shape = MaterialTheme.shapes.large
    val photoAction = stringResource(R.string.item_browse_photos)
    Box(
        modifier = Modifier.fillMaxWidth().aspectRatio(358f / 200f)
            .then(if (state.photoCount > 1) {
                Modifier.clickable(onClick = onNext).semantics { contentDescription = photoAction }
            } else {
                Modifier
            }),
    ) {
        PhotoPlaceholder(Modifier.matchParentSize(), shape = shape)
        if (showCounter && state.photoCount > 0) {
            StatusChip(
                stringResource(R.string.room_photo_index, state.photoIndex + 1, state.photoCount),
                modifier = Modifier.align(Alignment.TopEnd).padding(Spacing.X3).height(Spacing.X6),
                style = StatusChipStyle.OVERLAY_DARK,
            )
        }
        if (state.timestamp != null) {
            TimestampBadge(
                state.timestamp,
                modifier = Modifier.align(Alignment.BottomStart).padding(Spacing.X3).height(Spacing.X8),
                backgroundColor = colors.onSurface.copy(alpha = 0.68f), contentColor = colors.onPrimary,
            )
        }
    }
}

@Composable
private fun ItemConditionSection(state: ItemUiState, wrap: Boolean, onSelect: (ItemCondition) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(stringResource(R.string.item_condition), style = AppText.Text13Strong, color = AppTheme.extra.muted)
            if (state.suggestedByAi) {
                AiFieldIcon()
                Text(stringResource(R.string.item_condition_ai), style = AppText.Text13, color = AppTheme.extra.ai)
            }
        }
        ItemConditionPicker(
            selected = state.condition,
            options = ItemCondition.entries,
            onSelect = onSelect,
            enabled = !state.signed && (state.role == Role.OWNER),
            wrap = wrap,
        )
    }
}

@Composable
private fun ItemDescription(description: String, suggestedByAi: Boolean) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = MaterialTheme.shapes.medium,
    ) {
        Column(Modifier.padding(Spacing.X4), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                Text(stringResource(R.string.item_description), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                if (suggestedByAi) AiFieldIcon()
            }
            Text(description, style = MaterialTheme.typography.bodyMedium)
        }
    }
}

@Composable
private fun AiFieldIcon() {
    Icon(Icons.Rounded.AutoAwesome, contentDescription = null, Modifier.size(Spacing.X3), tint = AppTheme.extra.ai)
}

@Composable
private fun ItemLog(state: ItemUiState, onReply: (() -> Unit)?) {
    val colors = MaterialTheme.colorScheme
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(Spacing.X1),
        ) {
            Text(stringResource(R.string.item_evidence_log), Modifier.weight(1f), style = MaterialTheme.typography.titleLarge)
            StatusChip(
                stringResource(R.string.item_visible_to_both),
                modifier = Modifier.height(Spacing.X6),
                icon = Icons.Rounded.Lock,
                backgroundColor = colors.primaryContainer,
                textColor = colors.primary,
            )
        }
        Column {
            state.log.forEachIndexed { index, entry ->
                LogEntry(
                    entry = entry,
                    photoCount = state.photoCount,
                    connectsAbove = index > 0,
                    connectsBelow = index < state.log.lastIndex,
                    onReply = onReply,
                )
            }
        }
    }
}

@Composable
private fun LogEntry(
    entry: ItemLogEntry,
    photoCount: Int,
    connectsAbove: Boolean,
    connectsBelow: Boolean,
    onReply: (() -> Unit)?,
) {
    val colors = MaterialTheme.colorScheme
    val (heading, dot) = when (entry.kind) {
        ItemLogKind.PHOTO -> stringResource(R.string.item_photographed, photoCount) to colors.primary
        ItemLogKind.TENANT_CONFIRMED -> stringResource(R.string.item_tenant_confirmed) to AppTheme.extra.success
        ItemLogKind.COMMENT -> stringResource(R.string.item_comment) to AppTheme.extra.warning
    }
    Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min)) {
        TimelineMarker(
            dot, connectsAbove, connectsBelow,
            Modifier.fillMaxHeight().size(width = Spacing.X8 + Spacing.X1, height = Spacing.X5),
        )
        Column(Modifier.weight(1f).padding(top = Spacing.X1, bottom = Spacing.X3)) {
            Text(heading, style = MaterialTheme.typography.titleSmall)
            Text(entry.metadata, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
            if (entry.comment != null) {
                Surface(
                    modifier = Modifier.fillMaxWidth().padding(top = Spacing.X1),
                    shape = MaterialTheme.shapes.small,
                    color = AppTheme.extra.warningLight,
                    contentColor = colors.onSurface,
                ) {
                    Row(
                        Modifier.padding(Spacing.X2),
                        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(Modifier.weight(1f)) {
                            Text(stringResource(entry.comment), style = MaterialTheme.typography.bodyMedium)
                            if (onReply != null) {
                                Text(
                                    stringResource(R.string.item_reply),
                                    modifier = Modifier.clickable(onClick = onReply).padding(vertical = Spacing.X1),
                                    style = MaterialTheme.typography.labelMedium,
                                    color = AppTheme.extra.warning,
                                )
                            }
                        }
                        if (entry.hasPhoto) EvidenceThumbnail(Modifier.size(Dimens.ButtonHeightLarge))
                    }
                }
            }
        }
    }
}

@Composable
private fun TimelineMarker(
    dot: Color,
    connectsAbove: Boolean,
    connectsBelow: Boolean,
    modifier: Modifier = Modifier,
) {
    val colors = MaterialTheme.colorScheme
    val line = AppTheme.extra.line
    Box(modifier) {
        Canvas(Modifier.matchParentSize()) {
            val x = size.width / 2
            val center = (Spacing.X2 + Spacing.X3 / 2).toPx()
            val top = if (connectsAbove) 0f else center
            val bottom = if (connectsBelow) size.height else center
            drawLine(line, Offset(x, top), Offset(x, bottom), (Spacing.X1 / 2).toPx())
        }
        Box(
            Modifier.align(Alignment.TopCenter).padding(top = Spacing.X2).size(Spacing.X3)
                .background(dot, CircleShape).border(Spacing.X1 / 3, colors.surface, CircleShape),
        )
    }
}

@Composable
private fun ItemDisputeNote(dispute: ItemDispute) {
    val colors = MaterialTheme.colorScheme
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Surface(
            color = colors.errorContainer,
            contentColor = colors.onSurface,
            shape = MaterialTheme.shapes.large,
        ) {
            Column(Modifier.fillMaxWidth().padding(Spacing.X4), verticalArrangement = Arrangement.spacedBy(Spacing.X3)) {
                Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                    Avatar(
                        stringResource(dispute.initials), size = Spacing.X8 - Spacing.X1,
                        backgroundColor = AppTheme.extra.ai, textColor = colors.onPrimary,
                    )
                    Column(Modifier.weight(1f)) {
                        Text(
                            stringResource(R.string.item_tenant_disagrees, stringResource(dispute.tenant)),
                            style = MaterialTheme.typography.titleSmall, color = colors.error,
                        )
                        Text(dispute.timestamp, style = MaterialTheme.typography.bodySmall, color = colors.error)
                    }
                    StatusChip(
                        stringResource(R.string.room_review_disputed),
                        modifier = Modifier.height(Spacing.X6),
                        backgroundColor = colors.surface, textColor = colors.error,
                    )
                }
                Text(stringResource(dispute.comment), style = MaterialTheme.typography.bodyMedium)
                Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X3), verticalAlignment = Alignment.CenterVertically) {
                    EvidenceThumbnail(
                        modifier = Modifier.size(width = Spacing.X8 * 3, height = Spacing.X8 * 2),
                        timestamp = dispute.photoTimestamp,
                    )
                    Column {
                        Text(stringResource(R.string.item_tenant_photo), style = AppText.Text13Strong)
                        Text(stringResource(R.string.item_captured_in_app), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                    }
                }
            }
        }
        Text(stringResource(R.string.item_disagreement_hint), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
    }
}

@Composable
private fun ItemFooter(state: ItemUiState, ownerDispute: Boolean, onAction: (ItemAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val tenantReview = state.role == Role.TENANT && (state.reviewStatus == ReviewStatus.PENDING)
    val editableDraft = state.role == Role.OWNER && (state.reviewStatus == null)
    if (!state.rented && (state.signed || !(ownerDispute || tenantReview || editableDraft))) return

    Surface(color = colors.surface) {
        Column {
            HorizontalDivider(color = AppTheme.extra.line)
            val padding = Modifier.padding(horizontal = Dimens.ScreenPadding)
                .padding(top = Spacing.X3, bottom = Spacing.X5)
            when {
                state.rented -> PrimaryButton(
                    stringResource(R.string.item_report_problem),
                    onClick = { onAction(ItemAction.ReportProblem) },
                    modifier = padding,
                    height = Dimens.ButtonHeight,
                )
                ownerDispute -> EvidenceActionRow(
                    stringResource(R.string.item_keep), stringResource(R.string.item_accept_revision),
                    onSecondary = { onAction(ItemAction.KeepCondition) },
                    onPrimary = { onAction(ItemAction.AcceptRevision) },
                    modifier = padding,
                    primaryIcon = Icons.Rounded.Check,
                )
                tenantReview -> EvidenceActionRow(
                    stringResource(R.string.item_dispute), stringResource(R.string.item_confirm),
                    onSecondary = { onAction(ItemAction.Dispute) },
                    onPrimary = { onAction(ItemAction.Confirm) },
                    modifier = padding,
                    primaryIcon = Icons.Rounded.Check,
                )
                editableDraft -> EvidenceActionRow(
                    stringResource(R.string.item_delete), stringResource(R.string.item_add_photo),
                    onSecondary = { onAction(ItemAction.Delete) },
                    onPrimary = { onAction(ItemAction.AddPhoto) },
                    modifier = padding,
                )
            }
        }
    }
}

@Preview(name = "06 · Карточка предмета", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun ItemReviewPreview() {
    FixsnapTheme { ItemScreen(ItemPreviewData.TenantReview, {}) }
}

@Preview(name = "n06b · Владелец при споре", widthDp = 390, heightDp = 876, showBackground = true)
@Composable
private fun OwnerDisputePreview() {
    FixsnapTheme { ItemScreen(ItemPreviewData.Disputed, {}) }
}

@Preview(name = "Предмет в черновике", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun ItemDraftPreview() {
    FixsnapTheme { ItemScreen(ItemPreviewData.Draft, {}) }
}

@Preview(name = "Предмет после подписи", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun ItemSignedPreview() {
    FixsnapTheme { ItemScreen(ItemPreviewData.Signed, {}) }
}
