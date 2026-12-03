package com.example.fixsnap.feature.assistant

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowLeft
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.WarningAmber
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.AssistantNotice
import com.example.fixsnap.ui.components.EvidenceSheet
import com.example.fixsnap.ui.components.InventoryFooter
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.SecondaryButton
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun RepairStepScreen(state: RepairStepUiState, onAction: (RepairStepAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    val steps = state.guide.steps
    val step = steps[state.selectedStep]
    val last = state.selectedStep == steps.lastIndex
    BackHandler(enabled = state.stepsExpanded) { onAction(RepairStepAction.ToggleSteps) }
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Box {
            Column(Modifier.fillMaxSize()) {
                StepHeader(state, onAction)
                Column(
                    Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                        .padding(horizontal = Dimens.ScreenPadding).padding(top = Spacing.X4, bottom = Spacing.X4),
                    verticalArrangement = Arrangement.spacedBy(Spacing.X4),
                ) {
                    StepPhoto(step.photoLabel)
                    Text(stringResource(step.title), style = MaterialTheme.typography.headlineLarge)
                    if (step.detail != null) Text(stringResource(step.detail), style = MaterialTheme.typography.bodyLarge, color = AppTheme.extra.muted)
                    if (step.safetyNote != null) {
                        AssistantNotice(
                            title = stringResource(step.safetyNote),
                            icon = Icons.Rounded.WarningAmber, tint = AppTheme.extra.warning, color = AppTheme.extra.warningLight,
                        )
                    }
                    val materials = step.materials.ifEmpty { state.guide.materials }
                    if (materials.isNotEmpty()) StepMaterials(materials)
                    steps.getOrNull(state.selectedStep - 1)?.completion?.let { completion ->
                        AssistantNotice(
                            title = stringResource(R.string.assistant_done_step, state.selectedStep),
                            detail = stringResource(completion),
                            icon = Icons.Rounded.Check, tint = AppTheme.extra.success, color = AppTheme.extra.successLight,
                        )
                    }
                    Text(stringResource(R.string.assistant_repair_photo_hint), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                }
                InventoryFooter(hint = null) {
                    Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                        SecondaryButton(
                            stringResource(R.string.onboarding_back), { onAction(RepairStepAction.Previous) },
                            modifier = Modifier.weight(1f), enabled = state.selectedStep > 0,
                            icon = Icons.AutoMirrored.Rounded.KeyboardArrowLeft, height = Dimens.ButtonHeightLarge,
                        )
                        PrimaryButton(
                            text = stringResource(if (last) R.string.assistant_repair_take_photo else R.string.onboarding_next),
                            onClick = { onAction(if (last) RepairStepAction.TakeAfterPhoto else RepairStepAction.Next) },
                            modifier = Modifier.weight(1.85f),
                        )
                    }
                }
            }
            if (state.stepsExpanded) {
                StepListOverlay(state, onAction)
            }
        }
    }
}

@Composable
private fun StepHeader(state: RepairStepUiState, onAction: (RepairStepAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    Column {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X1)) {
            IconButton(onClick = { onAction(RepairStepAction.Close) }) {
                Icon(Icons.Rounded.Close, stringResource(R.string.dialog_cancel))
            }
            Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                Text(stringResource(R.string.assistant_repair_myself), style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
                Text(
                    stringResource(R.string.assistant_repair_step_index, state.selectedStep + 1, state.guide.steps.size),
                    style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted, textAlign = TextAlign.Center,
                )
            }
            TextButton(onClick = { onAction(RepairStepAction.ToggleSteps) }) {
                Text(stringResource(R.string.assistant_repair_all_steps), style = MaterialTheme.typography.titleSmall)
            }
        }
        Row(
            Modifier.fillMaxWidth().padding(horizontal = Spacing.X4).padding(top = Spacing.X2),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X1 + Spacing.X1 / 2),
        ) {
            state.guide.steps.indices.forEach { index ->
                Box(
                    Modifier.weight(1f).height(Spacing.X1)
                        .background(if (index <= state.selectedStep) colors.primary else AppTheme.extra.line, PillShape),
                )
            }
        }
    }
}

@Composable
private fun StepPhoto(label: Int?) {
    val colors = MaterialTheme.colorScheme
    Box(Modifier.fillMaxWidth().aspectRatio(358f / 220f)) {
        PhotoPlaceholder(Modifier.matchParentSize(), shape = MaterialTheme.shapes.large)
        if (label != null) {
            Row(
                modifier = Modifier.align(Alignment.Center).padding(top = Spacing.X8),
                verticalAlignment = Alignment.Top,
            ) {
                Box(Modifier.size(Dimens.ButtonHeightLarge).border(Spacing.X1 / 2, AppTheme.extra.detect, CircleShape))
                StatusChip(
                    stringResource(label),
                    backgroundColor = AppTheme.extra.detect,
                    textColor = colors.onSurface,
                )
            }
        }
    }
}

@Composable
private fun StepMaterials(materials: List<Int>) {
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Text(stringResource(R.string.assistant_needed), color = AppTheme.extra.muted, style = AppText.Text13Strong)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            materials.forEach { material ->
                Text(
                    stringResource(material), style = MaterialTheme.typography.titleSmall,
                    modifier = Modifier.clip(PillShape).background(MaterialTheme.colorScheme.surface)
                        .padding(horizontal = Spacing.X3, vertical = Spacing.X2),
                )
            }
        }
    }
}

@Composable
private fun StepListOverlay(state: RepairStepUiState, onAction: (RepairStepAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val close = stringResource(R.string.dialog_cancel)
    val title = stringResource(R.string.assistant_repair_all_steps)
    Box(Modifier.fillMaxSize()) {
        Box(
            Modifier.matchParentSize().background(colors.onSurface.copy(alpha = 0.54f))
                .clickable(role = Role.Button) { onAction(RepairStepAction.ToggleSteps) }.semantics { contentDescription = close },
        )
        EvidenceSheet(title, Modifier.align(Alignment.BottomCenter).fillMaxHeight(0.65f)) {
            Text(title, style = MaterialTheme.typography.titleLarge)
            Column(Modifier.fillMaxWidth().selectableGroup()) {
                state.guide.steps.forEachIndexed { index, step ->
                    val selected = index == state.selectedStep
                    Row(
                        modifier = Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight).clip(MaterialTheme.shapes.small)
                            .background(if (selected) colors.primaryContainer else colors.surface)
                            .selectable(selected, role = Role.RadioButton, onClick = { onAction(RepairStepAction.SelectStep(index)) })
                            .padding(Spacing.X3),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
                    ) {
                        Text((index + 1).toString(), style = MaterialTheme.typography.labelMedium, color = colors.primary)
                        Text(stringResource(step.title), style = MaterialTheme.typography.titleSmall)
                    }
                }
            }
        }
    }
}

@Preview(name = "n07e · Шаг ремонта", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun RepairStepPreview() {
    FixsnapTheme { RepairStepScreen(RepairStepPreviewData.SecondStep, {}) }
}
