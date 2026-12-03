package com.example.fixsnap.feature.compare

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Description
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material.icons.rounded.Image
import androidx.compose.material.icons.rounded.Link
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.Sync
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ChangeVerdict
import com.example.fixsnap.domain.model.ReviewStatus
import com.example.fixsnap.ui.components.AssistantNotice
import com.example.fixsnap.ui.components.Avatar
import com.example.fixsnap.ui.components.ChangeNumber
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.InspectionCard
import com.example.fixsnap.ui.components.InspectionChoice
import com.example.fixsnap.ui.components.InspectionInfo
import com.example.fixsnap.ui.components.InspectionLayout
import com.example.fixsnap.ui.components.InspectionSubmit
import com.example.fixsnap.ui.components.MarkedPhotoThumbnail
import com.example.fixsnap.ui.components.PossibleChangesCard
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.components.VerdictGrid
import com.example.fixsnap.ui.components.inventoryDashedBorder
import com.example.fixsnap.ui.components.labelResource
import com.example.fixsnap.ui.components.tint
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing
import java.text.NumberFormat
import java.util.Locale

@Composable
fun CompareScreen(state: CompareUiState, onAction: (CompareAction) -> Unit, modifier: Modifier = Modifier) {
    val content = state.content
    InspectionLayout(
        title = stringResource(state.title),
        subtitle = state.subtitle,
        onBack = { onAction(CompareAction.Back) },
        onShare = if (content is CompareContent.Tenant) null else ({ onAction(CompareAction.Share) }),
        modifier = modifier.imePadding(),
        top = { if (content is CompareContent.Owner) RoomFilters(content, onAction) },
        footer = { CompareFooter(content, onAction) },
    ) {
        when (content) {
            is CompareContent.Overview -> CompareOverview(content, onAction)
            is CompareContent.Owner -> OwnerComparison(content, onAction)
            is CompareContent.Tenant -> TenantComparison(content, onAction)
        }
    }
}

@Composable
private fun CompareOverview(content: CompareContent.Overview, onAction: (CompareAction) -> Unit) {
    ComparisonPhotos(content, onAction)
    AssistantNotice(
        stringResource(R.string.compare_summary), detail = stringResource(R.string.compare_summary_details),
        icon = Icons.Rounded.AutoAwesome, tint = AppTheme.extra.ai, color = AppTheme.extra.aiLight,
    )
    content.changes.forEach { change ->
        InspectionCard {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                ChangeNumber(change.number)
                ChangeTitle(change, Modifier.weight(1f))
                Confidence(change.confidence)
            }
            VerdictGrid(change.verdict) { onAction(CompareAction.Mark(change.number, it)) }
            InlineCompareAction(
                stringResource(R.string.compare_comment), { onAction(CompareAction.Comment(change.number)) },
                modifier = Modifier.align(Alignment.End),
            )
        }
    }
}

@Composable
private fun RoomFilters(content: CompareContent.Owner, onAction: (CompareAction) -> Unit) {
    val counts = content.changes.groupingBy { it.room }.eachCount().toMutableMap()
    content.mismatch?.let { counts[it.room] = (counts[it.room] ?: 0) + 1 }
    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).selectableGroup()
            .padding(horizontal = Dimens.ScreenPadding, vertical = Spacing.X1),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
    ) {
        RoomFilter(stringResource(R.string.properties_all), content.total, content.room == null) { onAction(CompareAction.SelectRoom(null)) }
        counts.forEach { (room, count) ->
            RoomFilter(stringResource(room), count, content.room == room) { onAction(CompareAction.SelectRoom(room)) }
        }
    }
}

@Composable
private fun RoomFilter(title: String, count: Int, selected: Boolean, onClick: () -> Unit) {
    InspectionChoice(
        stringResource(R.string.compare_room_filter, title, count), selected, onClick,
        modifier = Modifier, outlined = false, height = Spacing.X8,
    )
}

@Composable
private fun OwnerComparison(content: CompareContent.Owner, onAction: (CompareAction) -> Unit) {
    val room = content.room
    val remaining = content.total - content.marked
    val colors = MaterialTheme.colorScheme
    if (remaining > 0) {
        InspectionCard(color = AppTheme.extra.warningLight) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                Icon(Icons.Rounded.Edit, null, Modifier.size(Spacing.X4), tint = AppTheme.extra.warning)
                Text(
                    stringResource(R.string.compare_remaining, remaining), Modifier.weight(1f),
                    style = MaterialTheme.typography.titleSmall, color = AppTheme.extra.warning,
                )
                Text(stringResource(R.string.compare_progress_count, content.marked, content.total), style = AppText.Text13Strong, color = AppTheme.extra.warning)
            }
        }
    }
    content.changes.filter { room == null || it.room == room }.forEach { change ->
        OwnerChange(change, onAction)
    }
    val mismatch = content.mismatch
    if (mismatch != null && (room == null || mismatch.room == room)) {
        InspectionCard {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                IconDisc(Icons.Rounded.Sync, Spacing.X8 + Spacing.X1, AppTheme.extra.warningLight, AppTheme.extra.warning)
                Column(Modifier.weight(1f)) {
                    Text(stringResource(mismatch.title), style = MaterialTheme.typography.titleSmall)
                    Text(stringResource(R.string.compare_mismatch_detail, mismatch.number), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                }
                InlineCompareAction(stringResource(R.string.camera_retake), { onAction(CompareAction.Retake) })
            }
        }
    }
    val possible = content.possible.filter { room == null || it.room == room }
    if (possible.isNotEmpty()) {
        PossibleChangesCard(possible.size, content.possibleExpanded, { onAction(CompareAction.TogglePossible) }, showConfidence = true) {
            possible.forEach { change ->
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(stringResource(change.title), Modifier.weight(1f), style = MaterialTheme.typography.bodySmall)
                    Confidence(change.confidence)
                }
            }
        }
    }
    TextButton(
        onClick = { onAction(CompareAction.AddChange) },
        modifier = Modifier.fillMaxWidth().clip(MaterialTheme.shapes.medium).inventoryDashedBorder(Spacing.X4),
    ) {
        Icon(Icons.Rounded.Add, null, tint = colors.primary)
        Text(stringResource(R.string.compare_add_manual), Modifier.padding(start = Spacing.X2), style = MaterialTheme.typography.titleMedium)
    }
}

@Composable
private fun OwnerChange(change: CompareChange, onAction: (CompareAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val shape = MaterialTheme.shapes.medium
    val pending = change.verdict == null
    val border = if (pending) Modifier.border(Spacing.X1 / 3, AppTheme.extra.warning, shape) else Modifier
    InspectionCard(modifier = border) {
        Row(
            Modifier.fillMaxWidth(), verticalAlignment = Alignment.Top,
            horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
        ) {
            MarkedPhotoThumbnail(change.number)
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                    Text(stringResource(change.title), Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                    Confidence(change.confidence)
                }
                if (change.detail != null) {
                    Text(stringResource(change.detail), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                }
            }
        }
        VerdictGrid(change.verdict) { onAction(CompareAction.Mark(change.number, it)) }
        if (change.verdict == ChangeVerdict.DAMAGE) {
            if (change.response != ReviewStatus.DISPUTED) {
                Text(stringResource(R.string.compare_deduction), Modifier.padding(top = Spacing.X1), style = AppText.Text13Strong, color = AppTheme.extra.muted)
            }
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                DeductionField(change.deduction, Modifier.weight(1f), highlighted = change.estimate != null) {
                    onAction(CompareAction.EditDeduction(change.number, it))
                }
                if (change.response == ReviewStatus.DISPUTED) {
                    Row(
                        Modifier.weight(1f).clip(shape).background(colors.errorContainer).padding(Spacing.X2),
                        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X1),
                    ) {
                        Avatar(stringResource(R.string.uikit_tenant_initials), size = Spacing.X5, backgroundColor = AppTheme.extra.ai)
                        Text(stringResource(R.string.compare_anna_disputed), style = MaterialTheme.typography.labelSmall, color = colors.error)
                    }
                }
            }
            if (change.estimate != null) {
                Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X1), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.AutoAwesome, null, Modifier.size(Spacing.X3), tint = AppTheme.extra.ai)
                    Text(stringResource(change.estimate), Modifier.weight(1f), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.ai)
                    if (change.amount > 0) IconDisc(Icons.Rounded.Check, Spacing.X5, AppTheme.extra.successLight, AppTheme.extra.success)
                }
            }
        }
        if (change.response == ReviewStatus.DISPUTED) {
            InlineCompareAction(
                stringResource(R.string.compare_open_dispute, stringResource(R.string.compare_dispute_note)),
                { onAction(CompareAction.OpenDispute) }, tint = colors.error,
            )
        }
        if (change.relatedRequest != null && change.verdict == ChangeVerdict.FIXED_EARLIER) {
            InlineCompareAction(
                stringResource(change.relatedRequest), { onAction(CompareAction.OpenRequest) },
                tint = AppTheme.extra.success, icon = Icons.Rounded.Link,
            )
        }
    }
}

@Composable
private fun ChangeTitle(change: CompareChange, modifier: Modifier = Modifier) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
        Text(stringResource(change.title), style = MaterialTheme.typography.titleMedium)
        if (change.detail != null) {
            Text(stringResource(change.detail), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
    }
}

@Composable
private fun Confidence(value: Int) {
    StatusChip(stringResource(R.string.compare_percent, value), Modifier.height(Spacing.X6), style = StatusChipStyle.AI)
}

@Composable
private fun DeductionField(value: String, modifier: Modifier, highlighted: Boolean, onEdit: (String) -> Unit) {
    val label = stringResource(R.string.compare_deduction)
    val colors = MaterialTheme.colorScheme
    val accent = if (highlighted) colors.primary else colors.outline
    BasicTextField(
        value = value, onValueChange = onEdit, singleLine = true,
        modifier = modifier.semantics { contentDescription = label },
        textStyle = MaterialTheme.typography.titleMedium.copy(color = colors.onSurface),
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
        cursorBrush = SolidColor(colors.primary),
        decorationBox = { inner ->
            Row(
                Modifier.fillMaxWidth().height(Spacing.X8 + Spacing.X3)
                    .border(Spacing.X1 / 3, accent, MaterialTheme.shapes.small)
                    .padding(horizontal = Spacing.X4),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
            ) {
                Box(Modifier.weight(1f)) { inner() }
                Text(stringResource(R.string.compare_ruble), color = AppTheme.extra.muted)
            }
        },
    )
}

@Composable
private fun InlineCompareAction(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    tint: Color = MaterialTheme.colorScheme.primary,
    icon: ImageVector? = null,
) {
    Row(
        modifier = modifier.clip(MaterialTheme.shapes.small).clickable(role = Role.Button, onClick = onClick)
            .padding(vertical = Spacing.X1),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X1),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) Icon(icon, null, Modifier.size(Spacing.X4), tint = tint)
        Text(label, style = MaterialTheme.typography.labelMedium, color = tint)
    }
}

@Composable
private fun TenantComparison(content: CompareContent.Tenant, onAction: (CompareAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    InspectionInfo(stringResource(R.string.compare_tenant_hint), icon = Icons.Rounded.Edit)
    content.changes.forEach { change ->
        InspectionCard {
            Row(
                Modifier.fillMaxWidth(), verticalAlignment = Alignment.Top,
                horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
            ) {
                MarkedPhotoThumbnail(change.number)
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                    Text(stringResource(change.title), style = MaterialTheme.typography.titleMedium)
                    if (change.verdict != null) {
                        StatusChip(stringResource(change.verdict.labelResource()), backgroundColor = change.verdict.tint(), textColor = colors.onPrimary)
                    }
                }
                Text(amountLabel(change.amount), style = MaterialTheme.typography.titleMedium)
            }
            Row(
                Modifier.fillMaxWidth().selectableGroup().padding(top = Spacing.X1),
                horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                val agreed = change.response == ReviewStatus.CONFIRMED
                val disputed = change.response == ReviewStatus.DISPUTED
                InspectionChoice(
                    stringResource(R.string.compare_agree), agreed,
                    { onAction(CompareAction.Respond(change.number, ReviewStatus.CONFIRMED)) },
                    Modifier.weight(1f), selectedColor = AppTheme.extra.successLight,
                    selectedTextColor = AppTheme.extra.success, height = Dimens.ButtonHeight,
                    icon = if (agreed) Icons.Rounded.Check else null,
                    shape = MaterialTheme.shapes.small, selectedOutline = AppTheme.extra.success,
                )
                InspectionChoice(
                    stringResource(if (disputed) R.string.compare_disputed else R.string.item_dispute), disputed,
                    { onAction(CompareAction.Respond(change.number, ReviewStatus.DISPUTED)) },
                    Modifier.weight(1f), selectedColor = colors.errorContainer, selectedTextColor = colors.error,
                    height = Dimens.ButtonHeight, shape = MaterialTheme.shapes.small, selectedOutline = colors.error,
                )
            }
            if (change.response == ReviewStatus.DISPUTED && change.proofDate != null) {
                Surface(Modifier.fillMaxWidth(), color = colors.background, shape = MaterialTheme.shapes.small) {
                    Column(Modifier.padding(Spacing.X3), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                        Text(stringResource(R.string.compare_dispute_note), style = MaterialTheme.typography.titleSmall)
                        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X1), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Rounded.Image, null, Modifier.size(Spacing.X3), tint = AppTheme.extra.muted)
                            Text(stringResource(R.string.compare_proof, change.proofDate), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun amountLabel(amount: Long): String = if (amount == 0L) {
    stringResource(R.string.compare_amount_none)
} else {
    stringResource(R.string.compare_amount, NumberFormat.getIntegerInstance(Locale.forLanguageTag("ru")).format(amount))
}

@Composable
private fun amountLabel(amount: Int): String = amountLabel(amount.toLong())

@Composable
private fun CompareFooter(content: CompareContent, onAction: (CompareAction) -> Unit) {
    when (content) {
        is CompareContent.Overview -> InspectionSubmit(
            stringResource(R.string.compare_create_full_act), { onAction(CompareAction.CreateAct) }, Icons.Rounded.Description,
            hint = stringResource(R.string.compare_act_audience),
        )
        is CompareContent.Owner -> {
            val ready = content.total > 0 && content.marked == content.total
            InspectionSubmit(
                stringResource(R.string.compare_create_act), { onAction(CompareAction.CreateAct) }, Icons.Rounded.Description,
                enabled = ready,
                hint = if (ready) null else stringResource(R.string.compare_act_disabled_hint),
            )
        }
        is CompareContent.Tenant -> {
            val total = content.changes.sumOf { it.amount.toLong() }
            val disputed = content.changes.filter { it.response == ReviewStatus.DISPUTED }.sumOf { it.amount.toLong() }
            InspectionSubmit(
                label = if (content.remaining > 0) stringResource(R.string.compare_send_response_remaining, content.remaining)
                    else stringResource(R.string.compare_send_response),
                onClick = { onAction(CompareAction.SendResponse) },
                enabled = content.remaining == 0,
                summary = {
                    TotalLine(stringResource(R.string.compare_owner_deduction_total), total, MaterialTheme.colorScheme.onSurface)
                    TotalLine(stringResource(R.string.compare_disputed_total), disputed, MaterialTheme.colorScheme.error)
                },
            )
        }
    }
}

@Composable
private fun TotalLine(label: String, total: Long, tint: Color) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Text(label, Modifier.weight(1f), style = AppText.Text13, color = AppTheme.extra.muted)
        Text(amountLabel(total), style = MaterialTheme.typography.titleSmall, color = tint)
    }
}

@Preview(name = "08 · Сравнение фото", widthDp = 390, heightDp = 1210, showBackground = true)
@Composable
private fun CompareOverviewPreview() {
    FixsnapTheme { CompareScreen(ComparePreviewData.Overview, {}) }
}

@Preview(name = "n08b · Разметка владельца", widthDp = 390, heightDp = 1596, showBackground = true)
@Composable
private fun CompareOwnerPreview() {
    FixsnapTheme { CompareScreen(ComparePreviewData.owner(), {}) }
}

@Preview(name = "n08c · Ответ арендатора", widthDp = 390, heightDp = 1016, showBackground = true)
@Composable
private fun CompareTenantPreview() {
    FixsnapTheme { CompareScreen(ComparePreviewData.tenant(), {}) }
}
