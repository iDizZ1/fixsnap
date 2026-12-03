package com.example.fixsnap.feature.assistant

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.AssistantComposer
import com.example.fixsnap.ui.components.AssistantConversation
import com.example.fixsnap.ui.components.AssistantPanel
import com.example.fixsnap.ui.components.AssistantPhotoMessage
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun AiClarifyScreen(state: AiClarifyUiState, onAction: (AiClarifyAction) -> Unit, modifier: Modifier = Modifier) {
    val typography = MaterialTheme.typography
    AssistantConversation(
        context = stringResource(state.context),
        onBack = { onAction(AiClarifyAction.Back) },
        onHistory = { onAction(AiClarifyAction.History) },
        modifier = modifier,
        footer = {
            AssistantComposer(
                input = state.input,
                onInput = { onAction(AiClarifyAction.EditInput(it)) },
                onCamera = { onAction(AiClarifyAction.Retake) },
                onSend = { onAction(AiClarifyAction.SendMessage) },
            )
        },
    ) {
        AssistantPhotoMessage(
            text = stringResource(state.message.text),
            time = state.message.time,
            analysis = stringResource(R.string.assistant_analysis_time, state.message.analysisSeconds),
        )
        AssistantPanel {
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(stringResource(state.diagnosis), Modifier.weight(1f), style = typography.titleLarge)
                StatusChip(stringResource(R.string.assistant_percent, state.confidence), style = StatusChipStyle.AI)
            }
            Text(stringResource(state.detail), style = typography.bodyMedium, color = AppTheme.extra.muted)
        }
        AssistantPanel(color = AppTheme.extra.aiLight) {
            Text(
                stringResource(R.string.assistant_question_index, state.questionIndex, state.questionCount),
                style = typography.labelMedium, color = AppTheme.extra.ai,
            )
            Text(stringResource(state.question), style = typography.titleLarge)
            state.options.forEachIndexed { index, option ->
                ClarificationOption(
                    title = stringResource(option),
                    suggested = index == state.suggestedOption,
                    onClick = { onAction(AiClarifyAction.Choose(option)) },
                )
            }
        }
    }
}

@Composable
private fun ClarificationOption(title: String, suggested: Boolean, onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val border = if (suggested) Modifier.border(Spacing.X1 / 3, AppTheme.extra.ai, PillShape) else Modifier
    Box(
        modifier = Modifier.fillMaxWidth().heightIn(min = Spacing.X8)
            .clip(PillShape).background(colors.surface).then(border).clickable(role = Role.Button, onClick = onClick),
        contentAlignment = Alignment.CenterStart,
    ) {
        Text(
            title, Modifier.padding(horizontal = Spacing.X4, vertical = Spacing.X2),
            style = MaterialTheme.typography.titleSmall,
            color = if (suggested) AppTheme.extra.ai else colors.onSurface,
        )
    }
}

@Preview(name = "n07d · Уточняющий вопрос", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun AiClarifyPreview() {
    FixsnapTheme { AiClarifyScreen(AiClarifyPreviewData.Question, {}) }
}
