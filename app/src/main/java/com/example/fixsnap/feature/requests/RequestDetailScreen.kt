package com.example.fixsnap.feature.requests

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.Send
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Image
import androidx.compose.material.icons.rounded.MoreHoriz
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.feature.requests.RequestDetailAction.Tap
import com.example.fixsnap.ui.components.ActionCardRow
import com.example.fixsnap.ui.components.Avatar
import com.example.fixsnap.ui.components.InventoryFooter
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.RequestAssessmentCard
import com.example.fixsnap.ui.components.RequestPanel
import com.example.fixsnap.ui.components.RequestPhoto
import com.example.fixsnap.ui.components.RequestStatusBadge
import com.example.fixsnap.ui.components.SecondaryButton
import com.example.fixsnap.ui.components.SectionToolbar
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.ButtonShape
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun RequestDetailScreen(state: RequestDetailUiState, onAction: (RequestDetailAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            SectionToolbar(
                state.number?.let { stringResource(R.string.requests_number, it) } ?: stringResource(R.string.property_requests),
                { onAction(Tap.BACK) },
            ) {
                IconButton(onClick = { onAction(Tap.MORE) }) {
                    Icon(Icons.Rounded.MoreHoriz, stringResource(R.string.profile_more))
                }
            }
            Column(
                Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding).padding(top = Spacing.X1, bottom = Spacing.X4),
                verticalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                when (val content = state.content) {
                    is RequestDetailContent.Owner -> OwnerRequest(state, content, onAction)
                    is RequestDetailContent.Repair -> RepairRequest(state, content, onAction)
                }
            }
            InventoryFooter(hint = null) {
                when (state.content) {
                    is RequestDetailContent.Owner -> OwnerActions(onAction)
                    is RequestDetailContent.Repair -> RepairActions(onAction)
                }
            }
        }
    }
}

@Composable
private fun RequestHeading(state: RequestDetailUiState) {
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
        Text(stringResource(state.title), style = MaterialTheme.typography.headlineMedium)
        Text(stringResource(state.location), style = MaterialTheme.typography.bodyLarge, color = AppTheme.extra.muted)
    }
}

@Composable
private fun OwnerRequest(state: RequestDetailUiState, content: RequestDetailContent.Owner, onAction: (RequestDetailAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val photo = content.photos.getOrNull(content.selectedPhoto)
    if (photo != null) {
        RequestPhoto(
            photo, Modifier.fillMaxWidth().aspectRatio(358f / 200f),
            counter = if (content.photos.size > 1) stringResource(R.string.requests_photo_count, content.selectedPhoto + 1, content.photos.size) else null,
            onNext = { onAction(Tap.NEXT_PHOTO) },
        )
    }
    RequestHeading(state)
    FlowRow(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalArrangement = Arrangement.spacedBy(Spacing.X1), itemVerticalAlignment = Alignment.CenterVertically) {
        RequestStatusBadge(state.status, urgent = state.urgent)
        content.reporter?.let {
            Avatar(stringResource(R.string.uikit_tenant_initials), size = Spacing.X5 + Spacing.X1 / 2, backgroundColor = AppTheme.extra.ai)
            Text(stringResource(it), style = AppText.Text13, color = AppTheme.extra.muted)
        }
    }
    content.description?.let {
        RequestPanel(Modifier.padding(top = Spacing.X2)) {
            Text(stringResource(R.string.requests_description), style = AppText.Text13Strong, color = AppTheme.extra.muted)
            Text(stringResource(it), style = MaterialTheme.typography.bodyMedium)
        }
    }
    Assessment(content.assessment, onAction, verboseConfidence = true)
    if (content.timeline.isNotEmpty()) {
        Text(stringResource(R.string.requests_feed), style = MaterialTheme.typography.titleLarge)
        EventTimeline(content.timeline)
    }
    Surface(
        color = colors.surface, shape = ButtonShape,
        border = BorderStroke(Spacing.X1 / 4, colors.outline),
        modifier = Modifier.fillMaxWidth().padding(top = Spacing.X2),
    ) {
        Row(Modifier.padding(start = Spacing.X4, end = Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
            BasicTextField(
                value = content.comment, onValueChange = { onAction(RequestDetailAction.EditComment(it)) },
                modifier = Modifier.weight(1f), singleLine = true,
                textStyle = MaterialTheme.typography.bodyLarge.copy(color = colors.onSurface),
                cursorBrush = SolidColor(colors.primary),
                decorationBox = { field ->
                    Box {
                        if (content.comment.isEmpty()) Text(
                            stringResource(R.string.requests_comment),
                            style = MaterialTheme.typography.bodyLarge, color = AppTheme.extra.muted,
                        )
                        field()
                    }
                },
            )
            IconButton(onClick = { onAction(Tap.SEND_COMMENT) }, enabled = content.comment.isNotBlank()) {
                Box(Modifier.size(Spacing.X8).background(colors.primaryContainer, CircleShape), contentAlignment = Alignment.Center) {
                    Icon(Icons.AutoMirrored.Rounded.Send, stringResource(R.string.assistant_send), Modifier.size(Spacing.X4), tint = colors.primary)
                }
            }
        }
    }
}

@Composable
private fun EventTimeline(events: List<RequestEvent>) {
    val colors = MaterialTheme.colorScheme
    val extra = AppTheme.extra
    val markers = listOf(colors.primary, extra.ai, extra.warning)
    val dotInset = Spacing.X1
    val dotSize = Spacing.X2 + Spacing.X1 / 2
    Column {
        events.forEachIndexed { index, event ->
            Row(
                Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight).drawBehind {
                    if (index < events.lastIndex) {
                        val center = (dotInset + dotSize / 2).toPx()
                        drawLine(
                            color = extra.line,
                            start = Offset(center, (dotInset + dotSize + Spacing.X1 / 2).toPx()),
                            end = Offset(center, size.height + dotInset.toPx() / 2),
                            strokeWidth = (Spacing.X1 / 2).toPx(),
                        )
                    }
                },
                horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                Box(Modifier.padding(start = dotInset, top = dotInset).size(dotSize).background(markers[index % markers.size], CircleShape))
                Column(Modifier.weight(1f).padding(bottom = Spacing.X2)) {
                    Text(stringResource(event.title), style = MaterialTheme.typography.titleMedium)
                    Text(stringResource(event.description), style = AppText.Text13, color = extra.muted)
                }
            }
        }
    }
}

@Composable
private fun RepairRequest(state: RequestDetailUiState, content: RequestDetailContent.Repair, onAction: (RequestDetailAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    Box(Modifier.padding(top = Spacing.X3)) { RequestStatusBadge(state.status) }
    RequestHeading(state)
    Row(Modifier.padding(top = Spacing.X2), horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        RequestPhoto(content.before, Modifier.weight(1f).aspectRatio(175f / 150f), label = stringResource(R.string.requests_before))
        RequestPhoto(content.after, Modifier.weight(1f).aspectRatio(175f / 150f), label = stringResource(R.string.requests_after_repair), after = true)
    }
    Assessment(content.assessment, onAction)
    content.ownerResponseAt?.let { ownerResponseAt ->
        RequestPanel {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                Avatar(stringResource(R.string.uikit_owner_initials), size = Spacing.X8 - Spacing.X1)
                Column(Modifier.weight(1f)) {
                    Text(stringResource(R.string.onboarding_owner_signed), style = MaterialTheme.typography.titleMedium)
                    Text(ownerResponseAt, style = AppText.Text13, color = AppTheme.extra.muted)
                }
                StatusChip(stringResource(R.string.requests_compensation))
            }
            Text(stringResource(R.string.requests_compensation_note), style = MaterialTheme.typography.bodyLarge)
        }
    }
    ActionCardRow(
        stringResource(R.string.requests_repair_progress, content.stepsDone, content.stepsTotal),
        content.instructionSummary?.let { stringResource(it) }.orEmpty(),
        Icons.Rounded.Build, colors.onSurface, colors.surface,
        { onAction(Tap.INSTRUCTION) }, verticalPadding = Spacing.X3,
    )
    Text(stringResource(R.string.requests_feedback), style = MaterialTheme.typography.titleMedium)
    Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        FeedbackButton(stringResource(R.string.requests_helpful), content.helpful == true, Modifier.weight(1f)) {
            onAction(RequestDetailAction.Feedback(true))
        }
        FeedbackButton(stringResource(R.string.requests_unhelpful), content.helpful == false, Modifier.weight(1f)) {
            onAction(RequestDetailAction.Feedback(false))
        }
    }
}

@Composable
private fun Assessment(assessment: RequestAssessment, onAction: (RequestDetailAction) -> Unit, verboseConfidence: Boolean = false) {
    RequestAssessmentCard(
        stringResource(assessment.title), stringResource(assessment.description),
        assessment.confidence?.let { stringResource(if (verboseConfidence) R.string.requests_ai_confidence else R.string.compare_percent, it) },
        assessment.effort?.let { stringResource(it) }, assessment.cost?.let { stringResource(it) },
        onInstruction = if (assessment.showInstruction) ({ onAction(Tap.INSTRUCTION) }) else null,
    )
}

@Composable
private fun FeedbackButton(label: String, selected: Boolean, modifier: Modifier, onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val extra = AppTheme.extra
    OutlinedButton(
        onClick = onClick, modifier = modifier.heightIn(min = Dimens.ButtonHeight), shape = ButtonShape,
        colors = ButtonDefaults.outlinedButtonColors(
            containerColor = if (selected) extra.successLight else colors.surface,
            contentColor = if (selected) extra.success else colors.onSurface,
        ),
        border = BorderStroke(Spacing.X1 / 3, if (selected) extra.success else colors.outline),
    ) {
        if (selected) Icon(Icons.Rounded.Check, null, Modifier.size(Spacing.X4).padding(end = Spacing.X1))
        Text(label, style = MaterialTheme.typography.titleMedium)
    }
}

@Composable
private fun OwnerActions(onAction: (RequestDetailAction) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            Text(stringResource(R.string.requests_reply), style = MaterialTheme.typography.titleMedium)
            Text(stringResource(R.string.requests_reply_hint), style = AppText.Text13, color = AppTheme.extra.muted)
        }
        PrimaryButton(stringResource(R.string.requests_call), { onAction(Tap.CALL) }, height = Dimens.ButtonHeight, icon = Icons.Rounded.Build)
        SecondaryButton(stringResource(R.string.requests_compensate), { onAction(Tap.COMPENSATE) }, Modifier.fillMaxWidth())
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            TextButton(onClick = { onAction(Tap.REJECT) }) {
                Text(stringResource(R.string.requests_reject), color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.titleMedium)
            }
            TextButton(onClick = { onAction(Tap.CLOSE) }) {
                Text(stringResource(R.string.requests_close), style = MaterialTheme.typography.titleMedium)
            }
        }
    }
}

@Composable
private fun RepairActions(onAction: (RequestDetailAction) -> Unit) {
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(Spacing.X2), horizontalAlignment = Alignment.CenterHorizontally) {
        PrimaryButton(stringResource(R.string.requests_confirm_fix), { onAction(Tap.CONFIRM_REPAIR) }, icon = Icons.Rounded.Check)
        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X4)) {
            PhotoAction(stringResource(R.string.item_add_photo), Icons.Rounded.Image, Modifier.weight(1f)) { onAction(Tap.ADD_PHOTO) }
            PhotoAction(stringResource(R.string.camera_retake), Icons.Rounded.CameraAlt, Modifier.weight(1f)) { onAction(Tap.RETAKE) }
        }
        TextButton(onClick = { onAction(Tap.CANCEL) }) {
            Text(stringResource(R.string.requests_cancel), color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.titleMedium)
        }
    }
}

@Composable
private fun PhotoAction(label: String, icon: ImageVector, modifier: Modifier, onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    OutlinedButton(
        onClick = onClick, modifier = modifier.heightIn(min = Dimens.ButtonHeight), shape = ButtonShape,
        colors = ButtonDefaults.outlinedButtonColors(containerColor = colors.surface, contentColor = colors.onSurface),
        border = BorderStroke(Spacing.X1 / 3, colors.outline),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(Spacing.X2),
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
            Icon(icon, null, Modifier.size(Spacing.X4))
            Text(label, style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center)
        }
    }
}

@Preview(name = "n10b", showBackground = true, widthDp = 390, heightDp = 1100)
@Composable
private fun OwnerRequestPreview() {
    FixsnapTheme { RequestDetailScreen(RequestDetailPreviewData.OwnerReply, {}) }
}

@Preview(name = "n10c", showBackground = true, widthDp = 390, heightDp = 940)
@Composable
private fun RepairRequestPreview() {
    FixsnapTheme { RequestDetailScreen(RequestDetailPreviewData.Repair, {}) }
}

@Preview(name = "Срочная заявка", showBackground = true, widthDp = 390, heightDp = 784)
@Composable
private fun UrgentRequestPreview() {
    FixsnapTheme { RequestDetailScreen(RequestDetailPreviewData.Outlet, {}) }
}
