package com.example.fixsnap.feature.inspection

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.BiasAlignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.InspectionCard
import com.example.fixsnap.ui.components.InspectionLayout
import com.example.fixsnap.ui.components.InspectionSubmit
import com.example.fixsnap.ui.components.PhotoHighlight
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.PossibleChangesCard
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.components.VerdictGrid
import com.example.fixsnap.ui.components.inventoryQuantityString
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun InspectionReportScreen(state: InspectionReportUiState, onAction: (InspectionReportAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    val change = state.change
    InspectionLayout(
        title = stringResource(R.string.inspection_report_title),
        subtitle = stringResource(R.string.inspection_report_subtitle, state.date),
        onBack = { onAction(InspectionReportAction.Back) },
        onShare = { onAction(InspectionReportAction.Share) },
        modifier = modifier,
        footer = {
            InspectionSubmit(stringResource(R.string.inspection_save_report), { onAction(InspectionReportAction.Save) }, Icons.Rounded.Check)
        },
    ) {
        InspectionCard(color = AppTheme.extra.aiLight) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X3)) {
                IconDisc(Icons.Rounded.AutoAwesome, Spacing.X8, AppTheme.extra.ai, colors.onSecondary)
                Column {
                    Text(stringResource(R.string.inspection_report_found), style = MaterialTheme.typography.titleMedium)
                    Text(
                        stringResource(
                            R.string.inspection_report_totals,
                            inventoryQuantityString(R.array.property_room_count, state.rooms), state.pairs,
                        ),
                        style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted,
                    )
                }
            }
            Text(stringResource(R.string.inspection_report_note), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.ai)
        }
        Box(Modifier.fillMaxWidth().aspectRatio(358f / 180f)) {
            PhotoPlaceholder(Modifier.matchParentSize(), shape = MaterialTheme.shapes.large)
            PhotoHighlight(change.number, Modifier.align(BiasAlignment(-0.85f, 0.05f)))
        }
        InspectionCard {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.Top) {
                Column(Modifier.weight(1f)) {
                    Text(stringResource(change.title), style = MaterialTheme.typography.titleMedium)
                    if (change.detail != null) {
                        Text(stringResource(change.detail), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                    }
                }
                StatusChip(stringResource(R.string.compare_percent, change.confidence), Modifier.height(Spacing.X6), style = StatusChipStyle.AI)
            }
            VerdictGrid(change.verdict) { onAction(InspectionReportAction.Mark(it)) }
        }
        if (state.possible.isNotEmpty()) {
            PossibleChangesCard(state.possible.size, state.possibleExpanded, { onAction(InspectionReportAction.TogglePossible) }, showConfidence = false) {
                state.possible.forEach { possible ->
                    Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                        Text(stringResource(possible.title), Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                        StatusChip(stringResource(R.string.compare_percent, possible.confidence), style = StatusChipStyle.AI)
                    }
                }
            }
        }
    }
}

@Preview(name = "n08d · Отчёт осмотра", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun InspectionReportPreview() {
    FixsnapTheme { InspectionReportScreen(InspectionReportPreviewData.Report, {}) }
}
