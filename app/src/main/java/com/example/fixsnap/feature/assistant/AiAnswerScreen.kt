package com.example.fixsnap.feature.assistant

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.Send
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.ContentCopy
import androidx.compose.material.icons.rounded.Image
import androidx.compose.material.icons.rounded.LightMode
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.Phone
import androidx.compose.material.icons.rounded.ThumbDown
import androidx.compose.material.icons.rounded.ThumbUp
import androidx.compose.material.icons.rounded.WarningAmber
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.RepairDifficulty
import com.example.fixsnap.ui.components.AssistantComposer
import com.example.fixsnap.ui.components.AssistantConversation
import com.example.fixsnap.ui.components.AssistantNotice
import com.example.fixsnap.ui.components.AssistantOutlinedAction
import com.example.fixsnap.ui.components.AssistantPanel
import com.example.fixsnap.ui.components.AssistantPhotoMessage
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.SecondaryButton
import com.example.fixsnap.ui.components.SkeletonBox
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.components.inventoryQuantityString
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun AiAnswerScreen(state: AiAnswerUiState, onAction: (AiAnswerAction) -> Unit, modifier: Modifier = Modifier) {
    val response = state.response
    val loading = response == AiResponse.Loading
    AssistantConversation(
        context = state.context?.let { stringResource(it) },
        onBack = { onAction(AiAnswerAction.Back) },
        onHistory = { onAction(AiAnswerAction.History) },
        modifier = modifier,
        footer = {
            when {
                response is AiResponse.Danger -> DangerFooter(onAction)
                loading || response == AiResponse.Unrecognized || state.message != null -> AssistantComposer(
                    input = state.input,
                    onInput = { onAction(AiAnswerAction.EditInput(it)) },
                    onCamera = { onAction(AiAnswerAction.Retake) },
                    onSend = { onAction(AiAnswerAction.SendMessage) },
                    enabled = !loading,
                )
            }
        },
        afterContent = {
            if (response is AiResponse.Advice) AdviceActions(onAction)
        },
    ) {
        state.message?.let { message ->
            AssistantPhotoMessage(
                text = stringResource(message.text),
                time = message.time,
                analysis = if (loading) {
                    stringResource(R.string.loading_looking_at_photo)
                } else {
                    stringResource(R.string.assistant_analysis_time, message.analysisSeconds)
                },
                dark = message.darkPhoto,
                loading = loading,
            )
        }
        when (response) {
            is AiResponse.Advice -> AdviceContent(response.details, state.useful, onAction)
            is AiResponse.Danger -> DangerContent(response)
            AiResponse.Unrecognized -> UnrecognizedContent(onAction)
            AiResponse.Loading -> LoadingContent()
        }
    }
}

@Composable
private fun AdviceContent(advice: AiRepairAdvice, useful: Boolean?, onAction: (AiAnswerAction) -> Unit) {
    val typography = MaterialTheme.typography
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X3)) {
        AssistantPanel {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    stringResource(R.string.assistant_diagnosis), Modifier.weight(1f),
                    style = AppText.Overline, color = AppTheme.extra.muted,
                )
                StatusChip(stringResource(R.string.assistant_confidence, advice.confidence), style = StatusChipStyle.AI)
            }
            Text(stringResource(advice.title), style = typography.titleLarge.copy(fontWeight = FontWeight.Bold))
            Text(stringResource(advice.detail), style = typography.bodySmall, color = AppTheme.extra.muted)
        }
        AdviceSummary(advice)
        AssistantNotice(
            title = stringResource(R.string.assistant_agree_with_owner),
            icon = Icons.Rounded.WarningAmber, tint = AppTheme.extra.warning, color = AppTheme.extra.warningLight,
        )
        if (advice.guide.materials.isNotEmpty()) MaterialsCard(advice.guide.materials)
        InstructionsCard(advice.guide.steps, advice.showStepDetails)
        if (advice.callProfessionalDetail != null) {
            AssistantNotice(
                title = stringResource(R.string.assistant_call_pro),
                detail = stringResource(advice.callProfessionalDetail),
                icon = Icons.Rounded.WarningAmber, tint = AppTheme.extra.warning, color = AppTheme.extra.warningLight,
            )
        }
        CostCard(advice) { onAction(AiAnswerAction.CopyDescription) }
        FeedbackCard(useful) { onAction(AiAnswerAction.Rate(it)) }
        Text(
            stringResource(R.string.assistant_estimate_note),
            modifier = Modifier.fillMaxWidth(),
            style = typography.bodySmall, color = AppTheme.extra.muted, textAlign = TextAlign.Center,
        )
    }
}

@Composable
private fun AdviceSummary(advice: AiRepairAdvice) {
    val difficulty = when (advice.difficulty) {
        RepairDifficulty.EASY -> R.string.assistant_easy
        RepairDifficulty.MEDIUM -> R.string.assistant_medium
        RepairDifficulty.HARD -> R.string.assistant_hard
        RepairDifficulty.PRO_ONLY -> R.string.assistant_pro_only
    }
    Row(
        modifier = Modifier.fillMaxWidth().height(IntrinsicSize.Min),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
    ) {
        SummaryTile(
            stringResource(R.string.assistant_difficulty),
            stringResource(difficulty),
            advice.difficultyDetail?.let { stringResource(it) },
            Modifier.weight(1f).fillMaxHeight(),
            showScale = advice.difficultyDetail == null,
        )
        SummaryTile(
            stringResource(R.string.assistant_time), stringResource(advice.duration), stringResource(advice.durationDetail),
            Modifier.weight(1f).fillMaxHeight(),
        )
        SummaryTile(
            stringResource(R.string.assistant_materials), stringResource(advice.materialsPrice), stringResource(advice.materialsDetail),
            Modifier.weight(1f).fillMaxHeight(),
        )
    }
}

@Composable
private fun SummaryTile(label: String, value: String, detail: String?, modifier: Modifier, showScale: Boolean = false) {
    val typography = MaterialTheme.typography
    Surface(modifier, color = MaterialTheme.colorScheme.surface, shape = MaterialTheme.shapes.medium) {
        Column(Modifier.padding(horizontal = Spacing.X2, vertical = Spacing.X3), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
            Text(label, style = typography.bodySmall, color = AppTheme.extra.muted)
            Text(value, style = typography.titleLarge.copy(fontWeight = FontWeight.ExtraBold))
            if (detail != null) Text(detail, style = typography.labelSmall, color = AppTheme.extra.muted)
            if (showScale) {
                Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                    repeat(5) { index ->
                        Box(
                            Modifier.weight(1f).height(Spacing.X1)
                                .background(if (index < 2) AppTheme.extra.success else AppTheme.extra.line, PillShape),
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun MaterialsCard(materials: List<Int>) {
    AssistantPanel {
        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Rounded.Build, null, Modifier.size(Spacing.X5))
            Text(stringResource(R.string.assistant_tools), style = MaterialTheme.typography.titleLarge)
        }
        FlowRow(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            materials.forEach {
                Text(
                    stringResource(it),
                    modifier = Modifier.clip(PillShape).background(AppTheme.extra.fill)
                        .padding(horizontal = Spacing.X3, vertical = Spacing.X2),
                    style = MaterialTheme.typography.bodySmall,
                )
            }
        }
    }
}

@Composable
private fun InstructionsCard(steps: List<AiRepairStep>, showStepDetails: Boolean) {
    val colors = MaterialTheme.colorScheme
    AssistantPanel {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X1)) {
            Text(stringResource(R.string.assistant_instructions), Modifier.weight(1f), style = MaterialTheme.typography.titleLarge)
            StatusChip(
                inventoryQuantityString(R.array.assistant_step_count, steps.size),
                backgroundColor = colors.primaryContainer, textColor = colors.primary,
            )
        }
        steps.forEachIndexed { index, step ->
            Row(
                modifier = Modifier.fillMaxWidth().heightIn(min = Spacing.X8 + Spacing.X1),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                val safety = step.safetyNote != null
                Box(
                    Modifier.size(Dimens.ChipHeight)
                        .background(if (safety) AppTheme.extra.dangerLight else colors.primaryContainer, CircleShape),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        (index + 1).toString(),
                        style = MaterialTheme.typography.labelMedium,
                        color = if (safety) colors.error else colors.primary,
                    )
                }
                Column(Modifier.weight(1f)) {
                    Text(stringResource(step.title), style = MaterialTheme.typography.titleSmall)
                    val detail = step.safetyNote ?: step.detail.takeIf { showStepDetails }
                    if (detail != null) {
                        Text(
                            stringResource(detail), style = MaterialTheme.typography.bodySmall,
                            color = if (safety) colors.error else AppTheme.extra.muted,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun CostCard(advice: AiRepairAdvice, onCopy: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    AssistantPanel {
        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            Text(stringResource(advice.costTitle), Modifier.weight(1f), style = MaterialTheme.typography.titleSmall, color = AppTheme.extra.muted)
            if (advice.professional != null) Text(stringResource(advice.professional), style = MaterialTheme.typography.titleSmall)
        }
        Text(stringResource(advice.cost), style = MaterialTheme.typography.headlineLarge)
        Text(stringResource(R.string.assistant_city_cost), color = AppTheme.extra.muted, style = MaterialTheme.typography.bodySmall)
        Box(Modifier.fillMaxWidth().height(Spacing.X2).background(AppTheme.extra.fill, PillShape)) {
            Box(Modifier.align(Alignment.Center).fillMaxWidth(0.40f).fillMaxHeight().background(colors.primary, PillShape))
        }
        if (advice.costMin != null && advice.costMax != null) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(stringResource(advice.costMin), color = AppTheme.extra.muted, style = MaterialTheme.typography.bodySmall)
                Text(stringResource(advice.costMax), color = AppTheme.extra.muted, style = MaterialTheme.typography.bodySmall)
            }
        }
        AssistantOutlinedAction(
            stringResource(R.string.assistant_copy), Icons.Rounded.ContentCopy, onCopy,
            modifier = Modifier.padding(top = Spacing.X1),
        )
    }
}

@Composable
private fun FeedbackCard(useful: Boolean?, onRate: (Boolean) -> Unit) {
    val colors = MaterialTheme.colorScheme
    AssistantPanel {
        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
            Text(stringResource(R.string.assistant_helpful), Modifier.weight(1f), style = MaterialTheme.typography.titleMedium)
            listOf(true, false).forEach { vote ->
                val selected = vote == useful
                Surface(
                    onClick = { onRate(vote) }, shape = PillShape,
                    color = if (selected) colors.primaryContainer else AppTheme.extra.fill,
                    contentColor = if (selected) colors.primary else colors.onSurface,
                    modifier = Modifier.size(width = Spacing.X8 * 2, height = Spacing.X8 + Spacing.X1),
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            if (vote) Icons.Rounded.ThumbUp else Icons.Rounded.ThumbDown,
                            stringResource(if (vote) R.string.assistant_feedback_yes else R.string.assistant_feedback_no),
                            Modifier.size(Spacing.X4),
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun AdviceActions(onAction: (AiAnswerAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    Surface(color = colors.surface, contentColor = colors.onSurface) {
        Column(Modifier.fillMaxWidth()) {
            HorizontalDivider(color = AppTheme.extra.line)
            Column(
                modifier = Modifier.padding(Spacing.X4),
                verticalArrangement = Arrangement.spacedBy(Spacing.X2),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Text(stringResource(R.string.assistant_next_action), Modifier.fillMaxWidth(), style = MaterialTheme.typography.titleLarge)
                Text(stringResource(R.string.assistant_next_action_hint), Modifier.fillMaxWidth(), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                PrimaryButton(
                    stringResource(R.string.assistant_repair_myself), { onAction(AiAnswerAction.RepairMyself) },
                    modifier = Modifier.padding(top = Spacing.X1), icon = Icons.Rounded.Build,
                )
                SecondaryButton(
                    stringResource(R.string.dispute_send), { onAction(AiAnswerAction.SendToOwner) },
                    modifier = Modifier.fillMaxWidth(), icon = Icons.AutoMirrored.Rounded.Send, height = Dimens.ButtonHeightLarge,
                )
                TextButton(onClick = { onAction(AiAnswerAction.RecordOnly) }) {
                    Icon(Icons.Rounded.Lock, null, Modifier.size(Spacing.X4))
                    Text(stringResource(R.string.assistant_record_only), Modifier.padding(start = Spacing.X2), style = MaterialTheme.typography.labelLarge)
                }
            }
        }
    }
}

@Composable
private fun DangerContent(response: AiResponse.Danger) {
    val colors = MaterialTheme.colorScheme
    val typography = MaterialTheme.typography
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X3)) {
        AssistantPanel(color = colors.error, contentColor = colors.onError) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                Icon(Icons.Rounded.WarningAmber, null, Modifier.size(Spacing.X6))
                Text(stringResource(response.title), Modifier.weight(1f), style = typography.titleLarge.copy(fontWeight = FontWeight.Bold))
                StatusChip(
                    stringResource(R.string.assistant_percent, response.confidence),
                    backgroundColor = colors.onSurface.copy(alpha = 0.16f), textColor = colors.onError,
                )
            }
            Text(stringResource(response.detail), style = typography.bodyMedium)
        }
        AssistantPanel {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text(stringResource(R.string.assistant_difficulty), style = AppText.Text13, color = AppTheme.extra.muted)
                Text(stringResource(R.string.assistant_pro_only), style = typography.titleSmall, color = colors.error)
            }
            HorizontalDivider(color = AppTheme.extra.fill)
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                Text(stringResource(R.string.assistant_electrician), Modifier.weight(1f), style = AppText.Text13, color = AppTheme.extra.muted)
                Column(horizontalAlignment = Alignment.End) {
                    Text(stringResource(response.price), style = typography.titleSmall, textAlign = TextAlign.End)
                    Text(stringResource(R.string.assistant_city_cost), style = typography.labelSmall, color = AppTheme.extra.muted, textAlign = TextAlign.End)
                }
            }
        }
        AssistantNotice(
            title = stringResource(R.string.assistant_urgent_request, response.requestNumber),
            detail = stringResource(R.string.assistant_urgent_status),
            icon = Icons.Rounded.Check, tint = AppTheme.extra.success, color = AppTheme.extra.successLight,
        )
        Text(stringResource(R.string.assistant_hazard_note), style = typography.bodySmall, color = AppTheme.extra.muted)
    }
}

@Composable
private fun DangerFooter(onAction: (AiAnswerAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    Surface(color = colors.surface) {
        Column {
            HorizontalDivider(color = AppTheme.extra.line)
            Column(
                Modifier.fillMaxWidth().padding(horizontal = Spacing.X4, vertical = Spacing.X2),
                verticalArrangement = Arrangement.spacedBy(Spacing.X2),
            ) {
                PrimaryButton(
                    stringResource(R.string.assistant_emergency_call), { onAction(AiAnswerAction.CallEmergency) },
                    icon = Icons.Rounded.Phone, containerColor = colors.error, contentColor = colors.onError,
                    height = Dimens.ButtonHeight,
                )
                SecondaryButton(
                    stringResource(R.string.assistant_open_request), { onAction(AiAnswerAction.OpenRequest) },
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }
    }
}

@Composable
private fun UnrecognizedContent(onAction: (AiAnswerAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    AssistantPanel {
        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
            IconDisc(Icons.Rounded.Image, Spacing.X8 + Spacing.X1, AppTheme.extra.warningLight, AppTheme.extra.warning)
            Column {
                Text(stringResource(R.string.assistant_unrecognized_title), style = MaterialTheme.typography.titleMedium)
                Text(stringResource(R.string.assistant_unrecognized_detail), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
            }
        }
        Spacer(Modifier.height(Spacing.X1))
        RetakeHint(R.string.assistant_unrecognized_light, Icons.Rounded.LightMode)
        RetakeHint(R.string.assistant_unrecognized_close, Icons.Rounded.CameraAlt)
        RetakeHint(R.string.assistant_unrecognized_angles, Icons.Rounded.Image)
        PrimaryButton(
            stringResource(R.string.camera_retake), { onAction(AiAnswerAction.Retake) },
            modifier = Modifier.padding(top = Spacing.X2), containerColor = AppTheme.extra.ai,
            contentColor = colors.onSecondary, height = Dimens.ButtonHeight, icon = Icons.Rounded.CameraAlt,
        )
    }
    AssistantOutlinedAction(
        stringResource(R.string.assistant_send_without_analysis),
        icon = Icons.AutoMirrored.Rounded.Send,
        onClick = { onAction(AiAnswerAction.SendToOwner) },
    )
}

@Composable
private fun RetakeHint(label: Int, icon: ImageVector) {
    Row(
        Modifier.heightIn(min = Spacing.X6),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X3), verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, null, Modifier.size(Spacing.X4), tint = MaterialTheme.colorScheme.primary)
        Text(stringResource(label), style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
private fun LoadingContent() {
    AssistantPanel {
        val checks = listOf(
            R.string.assistant_loading_quality, R.string.assistant_loading_diagnosis,
            R.string.assistant_loading_safety, R.string.assistant_loading_cost,
        )
        checks.forEachIndexed { index, check ->
            Row(
                Modifier.heightIn(min = Spacing.X6),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                when (index) {
                    0 -> IconDisc(Icons.Rounded.Check, Spacing.X5, AppTheme.extra.successLight, AppTheme.extra.success)
                    1 -> CircularProgressIndicator(
                        progress = { 0.30f }, modifier = Modifier.size(Spacing.X5), color = AppTheme.extra.ai,
                        trackColor = AppTheme.extra.aiLight, strokeWidth = Spacing.X1 / 2,
                    )
                    else -> Box(Modifier.size(Spacing.X5).border(Spacing.X1 / 2, AppTheme.extra.line, CircleShape))
                }
                Text(
                    stringResource(check), style = MaterialTheme.typography.titleSmall,
                    color = if (index <= 1) MaterialTheme.colorScheme.onSurface else AppTheme.extra.subtle,
                )
            }
        }
        HorizontalDivider(Modifier.padding(vertical = Spacing.X1), color = AppTheme.extra.fill)
        listOf(0.68f, 0.92f, 0.49f).forEach { fraction ->
            SkeletonBox(Modifier.fillMaxWidth(fraction).height(Spacing.X2), cornerRadius = Spacing.X1)
        }
    }
    Text(
        stringResource(R.string.assistant_loading_duration), Modifier.fillMaxWidth().padding(top = Spacing.X1),
        style = MaterialTheme.typography.bodySmall, textAlign = TextAlign.Center, color = AppTheme.extra.muted,
    )
}

@Preview(name = "07 · Пример с трещиной", widthDp = 390, heightDp = 1920, showBackground = true)
@Composable
private fun AiCrackAnswerPreview() {
    FixsnapTheme { AiAnswerScreen(AiAnswerPreviewData.Crack, {}) }
}

@Preview(name = "n07b · Ответ и действия", widthDp = 390, heightDp = 1296, showBackground = true)
@Composable
private fun AiAnswerPreview() {
    FixsnapTheme { AiAnswerScreen(AiAnswerPreviewData.Siphon, {}) }
}

@Preview(name = "n07c · Опасный случай", widthDp = 390, heightDp = 876, showBackground = true)
@Composable
private fun AiDangerPreview() {
    FixsnapTheme { AiAnswerScreen(AiAnswerPreviewData.Danger, {}) }
}

@Preview(name = "n07f · Фото не распознано", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun AiUnrecognizedPreview() {
    FixsnapTheme { AiAnswerScreen(AiAnswerPreviewData.Unrecognized, {}) }
}

@Preview(name = "n15b · Загрузка", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun AiLoadingPreview() {
    FixsnapTheme { AiAnswerScreen(AiAnswerPreviewData.Loading, {}) }
}
