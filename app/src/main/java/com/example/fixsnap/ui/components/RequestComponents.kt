package com.example.fixsnap.ui.components

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.KeyboardArrowDown
import androidx.compose.material.icons.rounded.WarningAmber
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.RequestStatus
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
internal fun RequestStatusBadge(status: RequestStatus, urgent: Boolean = false) {
    val colors = MaterialTheme.colorScheme
    val (label, style) = when (status) {
        RequestStatus.NEW -> R.string.requests_status_new to StatusChipStyle.NEUTRAL
        RequestStatus.WITH_OWNER -> R.string.requests_status_owner to StatusChipStyle.WORN
        RequestStatus.IN_PROGRESS -> R.string.requests_status_progress to StatusChipStyle.NEUTRAL
        RequestStatus.RESOLVED -> R.string.requests_status_resolved to StatusChipStyle.GOOD
        RequestStatus.REJECTED -> R.string.requests_status_rejected to StatusChipStyle.DAMAGED
    }
    FlowRow(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
        if (urgent) {
            StatusChip(
                stringResource(R.string.requests_urgent), Modifier.height(Spacing.X5 + Spacing.X1 / 2),
                icon = Icons.Rounded.WarningAmber, backgroundColor = colors.error, textColor = colors.onError,
            )
        }
        StatusChip(
            stringResource(label), Modifier.height(Spacing.X5 + Spacing.X1 / 2), style,
            backgroundColor = if (status == RequestStatus.NEW) colors.primaryContainer else null,
            textColor = when (status) {
                RequestStatus.NEW -> colors.primary
                RequestStatus.IN_PROGRESS -> colors.onSurface
                else -> null
            },
        )
    }
}

@Composable
internal fun RequestPhoto(
    timestamp: String,
    modifier: Modifier = Modifier,
    label: String? = null,
    counter: String? = null,
    after: Boolean = false,
    onNext: (() -> Unit)? = null,
) {
    val colors = MaterialTheme.colorScheme
    Box(modifier) {
        PhotoPlaceholder(Modifier.matchParentSize(), shape = MaterialTheme.shapes.medium)
        if (label != null) {
            StatusChip(
                label, Modifier.align(Alignment.TopStart).padding(Spacing.X2),
                backgroundColor = if (after) colors.primary else colors.onSurface, textColor = colors.onPrimary,
            )
        }
        if (counter != null) {
            val counterModifier = Modifier.align(Alignment.TopEnd).padding(Spacing.X3)
            StatusChip(
                counter,
                if (onNext == null) counterModifier else counterModifier.clickable(onClick = onNext),
                style = StatusChipStyle.OVERLAY_DARK,
            )
        }
        TimestampBadge(timestamp, Modifier.align(Alignment.BottomStart).padding(Spacing.X2).height(requestTimestampHeight(label != null)))
    }
}

private fun requestTimestampHeight(compact: Boolean) = if (compact) Spacing.X6 else Spacing.X8

@Composable
internal fun RequestAssessmentCard(
    title: String,
    description: String,
    confidence: String?,
    effort: String? = null,
    cost: String? = null,
    onInstruction: (() -> Unit)? = null,
) {
    val colors = MaterialTheme.colorScheme
    val extra = AppTheme.extra
    RequestPanel(color = extra.aiLight) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            IconDisc(Icons.Rounded.AutoAwesome, Spacing.X8 - Spacing.X1, extra.ai, colors.onSecondary)
            Text(title, Modifier.weight(1f), style = MaterialTheme.typography.titleMedium)
            if (confidence != null) {
                StatusChip(confidence, Modifier.height(Spacing.X5 + Spacing.X1 / 2), backgroundColor = colors.surface, textColor = extra.ai)
            }
        }
        Text(description, style = if (onInstruction == null) MaterialTheme.typography.bodyMedium else MaterialTheme.typography.titleMedium)
        if (effort != null || cost != null) {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(Spacing.X1), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                if (effort != null) StatusChip(effort, Modifier.height(Spacing.X5 + Spacing.X1 / 2), backgroundColor = colors.surface, textColor = extra.success)
                if (cost != null) StatusChip(cost, Modifier.height(Spacing.X5 + Spacing.X1 / 2), backgroundColor = colors.surface, textColor = colors.onSurface)
            }
        }
        if (onInstruction != null) {
            Row(Modifier.clickable(onClick = onInstruction), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                Text(stringResource(R.string.requests_instruction_show), style = MaterialTheme.typography.titleSmall, color = extra.ai)
                Icon(Icons.Rounded.KeyboardArrowDown, null, tint = extra.ai)
            }
        }
    }
}

@Composable
internal fun RequestPanel(
    modifier: Modifier = Modifier,
    color: Color = MaterialTheme.colorScheme.surface,
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(
        modifier.fillMaxWidth(), color = color,
        contentColor = MaterialTheme.colorScheme.onSurface, shape = MaterialTheme.shapes.medium,
    ) {
        Column(
            Modifier.padding(horizontal = Spacing.X4, vertical = Spacing.X3),
            verticalArrangement = Arrangement.spacedBy(Spacing.X1 + Spacing.X1 / 2),
            content = content,
        )
    }
}

@Preview(showBackground = true, widthDp = 390)
@Composable
private fun RequestComponentsPreview() {
    FixsnapTheme {
        Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            RequestStatusBadge(RequestStatus.WITH_OWNER, urgent = true)
            RequestPhoto(stringResource(R.string.requests_photo_count, 1, 3), Modifier.fillMaxWidth().height(Spacing.X8 * 3))
            RequestAssessmentCard(stringResource(R.string.requests_ai_title), stringResource(R.string.requests_leak_diagnosis), stringResource(R.string.requests_ai_confidence, 82))
        }
    }
}
