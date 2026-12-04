package com.example.fixsnap.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowLeft
import androidx.compose.material.icons.rounded.Check
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.rounded.FileDownload
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ActStatus
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.ButtonShape
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing
import java.text.NumberFormat
import java.util.Locale

@Composable
internal fun ActToolbar(
    title: String,
    onBack: () -> Unit,
    actionIcon: ImageVector? = null,
    actionDescription: String? = null,
    onAction: () -> Unit = {},
) {
    Row(
        Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconButton(onClick = onBack) {
            Icon(Icons.AutoMirrored.Rounded.KeyboardArrowLeft, stringResource(R.string.onboarding_back))
        }
        Text(title, Modifier.weight(1f), style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
        if (actionIcon != null) {
            IconButton(onClick = onAction) { Icon(actionIcon, actionDescription) }
        } else {
            Box(Modifier.width(Dimens.ButtonHeight))
        }
    }
}

@Composable
internal fun ActStatusChip(status: ActStatus, label: String? = null) {
    val (resource, style) = when (status) {
        ActStatus.DRAFT -> R.string.act_status_draft to StatusChipStyle.NEUTRAL
        ActStatus.IN_REVIEW -> R.string.act_status_review to StatusChipStyle.NEUTRAL
        ActStatus.AWAITING_SIGNATURE -> R.string.act_status_waiting to StatusChipStyle.WORN
        ActStatus.SIGNED -> R.string.act_status_signed to StatusChipStyle.GOOD
        ActStatus.SIGNED_WITH_DISAGREEMENTS -> R.string.act_status_disagreements to StatusChipStyle.DAMAGED
    }
    val icon = if (status == ActStatus.SIGNED || status == ActStatus.SIGNED_WITH_DISAGREEMENTS) Icons.Outlined.Lock else null
    ActChip(label ?: stringResource(resource), style, icon)
}

@Composable
internal fun ActChip(text: String, style: StatusChipStyle, icon: ImageVector? = null) {
    val typography = MaterialTheme.typography
    MaterialTheme(typography = typography.copy(labelMedium = typography.labelSmall)) {
        StatusChip(text, Modifier.height(Spacing.X5 + Spacing.X1 / 2), style, icon)
    }
}

@Composable
internal fun ActDownloadButton(onClick: () -> Unit, modifier: Modifier = Modifier) {
    Button(
        onClick = onClick,
        modifier = modifier.heightIn(min = Dimens.ButtonHeight),
        shape = ButtonShape,
        contentPadding = PaddingValues(horizontal = Spacing.X2, vertical = Spacing.X2),
    ) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Rounded.FileDownload, null, Modifier.size(Spacing.X5))
            Text(
                stringResource(R.string.act_download_pdf),
                style = MaterialTheme.typography.titleMedium,
                textAlign = TextAlign.Center,
            )
        }
    }
}

@Composable
internal fun actCurrency(amount: Int): String {
    val number = NumberFormat.getIntegerInstance(Locale.forLanguageTag("ru")).format(amount)
    return stringResource(R.string.act_currency, number)
}

@Composable
internal fun ActAmountLine(
    label: String,
    amount: String,
    mutedLabel: Boolean = false,
    negative: Boolean = false,
    prominent: Boolean = false,
) {
    val colors = MaterialTheme.colorScheme
    val typography = MaterialTheme.typography
    Row(
        Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
    ) {
        Text(
            label, Modifier.weight(1f),
            style = if (prominent) typography.titleLarge else typography.titleMedium,
            color = if (mutedLabel) AppTheme.extra.muted else colors.onSurface,
        )
        Text(
            amount,
            style = if (prominent) typography.headlineMedium else typography.titleMedium,
            color = if (negative) colors.error else colors.onSurface,
            textAlign = TextAlign.End,
        )
    }
}

@Composable
internal fun ActAmountSummary(
    deposit: Int,
    deduction: Int,
    refund: Int,
    sheet: Boolean = false,
    note: String? = null,
    showDeductionTotal: Boolean = false,
) {
    val colors = MaterialTheme.colorScheme
    InspectionCard(color = if (sheet) colors.background else colors.surface) {
        ActAmountLine(stringResource(R.string.act_deposit), actCurrency(deposit), mutedLabel = true)
        ActAmountLine(
            stringResource(if (showDeductionTotal) R.string.act_to_deduct else R.string.act_deduction),
            if (sheet || showDeductionTotal) actCurrency(deduction)
            else stringResource(R.string.act_negative_amount, actCurrency(deduction)),
            mutedLabel = !showDeductionTotal,
            negative = !sheet && !showDeductionTotal,
        )
        HorizontalDivider(color = AppTheme.extra.line)
        ActAmountLine(stringResource(R.string.act_refund), actCurrency(refund), prominent = true)
        if (note != null) {
            Text(note, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
    }
}

@Composable
internal fun ActSection(title: String, content: @Composable ColumnScope.() -> Unit) {
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Text(title, style = MaterialTheme.typography.titleMedium)
        content()
    }
}

@Composable
internal fun ActConsent(accepted: Boolean, onToggle: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Row(
        verticalAlignment = Alignment.Top,
        horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        modifier = Modifier.fillMaxWidth().toggleable(accepted, role = Role.Checkbox, onValueChange = { onToggle() }),
    ) {
        Surface(
            color = if (accepted) colors.primary else colors.surface,
            shape = MaterialTheme.shapes.extraSmall,
            border = if (accepted) null else BorderStroke(Spacing.X1 / 4, colors.outline),
        ) {
            Box(Modifier.size(Spacing.X5 + Spacing.X1 / 2), contentAlignment = Alignment.Center) {
                if (accepted) Icon(Icons.Rounded.Check, null, Modifier.size(Spacing.X4), tint = colors.onPrimary)
            }
        }
        Text(stringResource(R.string.act_sign_accepted), Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
    }
}

@Preview(showBackground = true, widthDp = 390)
@Composable
private fun ActComponentsPreview() {
    FixsnapTheme {
        Column {
            ActToolbar(stringResource(R.string.act_return), {})
            ActStatusChip(ActStatus.SIGNED_WITH_DISAGREEMENTS)
            ActAmountSummary(60_000, 7_400, 52_600)
            ActDownloadButton({})
            ActConsent(accepted = true, onToggle = {})
        }
    }
}
