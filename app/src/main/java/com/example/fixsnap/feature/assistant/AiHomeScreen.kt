package com.example.fixsnap.feature.assistant

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AccessTime
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.Compare
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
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
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.ActionCardRow
import com.example.fixsnap.ui.components.AppBottomBar
import com.example.fixsnap.ui.components.AssistantHeader
import com.example.fixsnap.ui.components.BottomTab
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun AiHomeScreen(state: AiHomeUiState, onAction: (AiHomeAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    BackHandler(enabled = state.historyOnly) { onAction(AiHomeAction.Back) }
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            if (state.historyOnly) {
                AssistantHeader(stringResource(R.string.assistant_history), onBack = { onAction(AiHomeAction.Back) })
            }
            Column(
                Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding).padding(top = Spacing.X6, bottom = Spacing.X4),
                verticalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                if (!state.historyOnly) {
                    Row(
                        Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
                    ) {
                        Text(stringResource(R.string.assistant_title), Modifier.weight(1f), style = MaterialTheme.typography.headlineLarge)
                        IconButton(
                            onClick = { onAction(AiHomeAction.ShowHistory) },
                            modifier = Modifier.background(colors.surface, CircleShape),
                        ) {
                            Icon(Icons.Rounded.AccessTime, stringResource(R.string.assistant_history))
                        }
                    }
                    ConsultationHero { onAction(AiHomeAction.NewConsultation) }
                    ActionCardRow(
                        title = stringResource(R.string.assistant_compare),
                        detail = stringResource(R.string.assistant_compare_hint),
                        icon = Icons.Rounded.Compare,
                        tint = colors.primary,
                        iconBackground = colors.primaryContainer,
                        onClick = { onAction(AiHomeAction.Compare) },
                    )
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        Text(stringResource(R.string.assistant_history), Modifier.weight(1f), style = MaterialTheme.typography.titleLarge)
                        TextButton(onClick = { onAction(AiHomeAction.ShowHistory) }) { Text(stringResource(R.string.properties_all)) }
                    }
                }
                state.consultations.forEach { consultation ->
                    ConsultationRow(consultation) { onAction(AiHomeAction.OpenConsultation(consultation.example)) }
                }
            }
            AppBottomBar(
                selectedTab = BottomTab.AI,
                onTabSelected = { onAction(AiHomeAction.Tab(it)) },
                onCameraClick = { onAction(AiHomeAction.Camera) },
            )
        }
    }
}

@Composable
private fun ConsultationHero(onStart: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val ai = AppTheme.extra.ai
    Box(Modifier.fillMaxWidth().clip(MaterialTheme.shapes.large).background(ai)) {
        Box(Modifier.align(Alignment.TopEnd).size(Spacing.X8 * 4).background(colors.onSecondary.copy(alpha = 0.09f), CircleShape))
        Box(Modifier.align(Alignment.BottomEnd).size(Spacing.X8 * 2).background(colors.onSecondary.copy(alpha = 0.09f), CircleShape))
        Column(Modifier.padding(Spacing.X4), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            IconDisc(Icons.Rounded.CameraAlt, Spacing.X5 * 2, colors.surface, ai)
            Text(
                stringResource(R.string.assistant_home_question), Modifier.padding(top = Spacing.X1),
                style = MaterialTheme.typography.headlineMedium, color = colors.onSecondary,
            )
            Text(stringResource(R.string.assistant_home_hint), style = MaterialTheme.typography.bodySmall, color = colors.onSecondary)
            Button(
                onClick = onStart, shape = PillShape,
                colors = ButtonDefaults.buttonColors(containerColor = colors.surface, contentColor = ai),
            ) {
                Text(stringResource(R.string.assistant_new), style = MaterialTheme.typography.titleSmall)
            }
        }
    }
}

@Composable
private fun ConsultationRow(consultation: AiConsultation, onOpen: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val (label, tint) = when (consultation.example) {
        AiConsultationExample.CRACK -> stringResource(R.string.assistant_easy) to AppTheme.extra.success
        AiConsultationExample.SIPHON -> consultation.requestNumber?.let { stringResource(R.string.assistant_history_request, it) } to colors.primary
        AiConsultationExample.OUTLET -> stringResource(R.string.assistant_history_danger) to colors.error
    }
    Surface(onClick = onOpen, color = colors.surface, shape = MaterialTheme.shapes.large) {
        Row(
            Modifier.fillMaxWidth().padding(Spacing.X3),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        ) {
            PhotoPlaceholder(Modifier.size(Dimens.ButtonHeightLarge))
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                Text(stringResource(consultation.title), style = MaterialTheme.typography.titleMedium)
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(Spacing.X1), verticalAlignment = Alignment.Bottom) {
                    Text(
                        stringResource(R.string.assistant_history_metadata, stringResource(consultation.room), consultation.date),
                        modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted,
                    )
                    if (label != null) Text(label, style = MaterialTheme.typography.labelMedium, color = tint)
                }
            }
        }
    }
}

@Preview(name = "na3 · Вкладка AI", widthDp = 390, heightDp = 856, showBackground = true)
@Composable
private fun AiHomePreview() {
    FixsnapTheme { AiHomeScreen(AiHomePreviewData.Home, {}) }
}

@Preview(name = "AI · История консультаций", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun AiHistoryPreview() {
    FixsnapTheme { AiHomeScreen(AiHomePreviewData.Home.copy(historyOnly = true), {}) }
}
