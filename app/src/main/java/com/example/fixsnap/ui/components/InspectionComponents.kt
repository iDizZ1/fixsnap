package com.example.fixsnap.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowLeft
import androidx.compose.material.icons.rounded.IosShare
import androidx.compose.material.icons.rounded.KeyboardArrowDown
import androidx.compose.material.icons.rounded.KeyboardArrowUp
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.progressBarRangeInfo
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ChangeVerdict
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
internal fun InspectionLayout(
    title: String,
    onBack: () -> Unit,
    modifier: Modifier = Modifier,
    subtitle: String? = null,
    onShare: (() -> Unit)? = null,
    top: @Composable () -> Unit = {},
    footer: @Composable () -> Unit = {},
    content: @Composable ColumnScope.() -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            Row(
                Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                IconButton(onClick = onBack) {
                    Icon(Icons.AutoMirrored.Rounded.KeyboardArrowLeft, stringResource(R.string.onboarding_back))
                }
                Column(
                    Modifier.weight(1f).padding(vertical = Spacing.X2),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Text(title, style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
                    if (subtitle != null) {
                        Text(subtitle, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted, textAlign = TextAlign.Center)
                    }
                }
                if (onShare != null) {
                    IconButton(onClick = onShare) {
                        Icon(Icons.Rounded.IosShare, stringResource(R.string.property_share))
                    }
                } else {
                    Box(Modifier.size(Dimens.ButtonHeight))
                }
            }
            top()
            Column(
                modifier = Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding).padding(top = Spacing.X2, bottom = Spacing.X3),
                verticalArrangement = Arrangement.spacedBy(Spacing.X3),
                content = content,
            )
            footer()
        }
    }
}

@Composable
internal fun InspectionCard(
    modifier: Modifier = Modifier,
    color: Color = MaterialTheme.colorScheme.surface,
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(modifier.fillMaxWidth(), shape = MaterialTheme.shapes.medium, color = color, contentColor = MaterialTheme.colorScheme.onSurface) {
        Column(Modifier.padding(Spacing.X4), verticalArrangement = Arrangement.spacedBy(Spacing.X2), content = content)
    }
}

@Composable
internal fun InspectionInfo(text: String, icon: ImageVector, showIconDisc: Boolean = false) {
    val colors = MaterialTheme.colorScheme
    InspectionCard(color = colors.primaryContainer) {
        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X3), verticalAlignment = Alignment.CenterVertically) {
            if (showIconDisc) {
                IconDisc(icon, Spacing.X8 + Spacing.X1, colors.surface, colors.primary)
            } else {
                Icon(icon, null, Modifier.size(Spacing.X4), tint = colors.primary)
            }
            Text(text, style = AppText.Text13, color = colors.onSurface)
        }
    }
}

@Composable
internal fun InspectionProgressBar(
    progress: Float,
    modifier: Modifier = Modifier,
    color: Color = MaterialTheme.colorScheme.primary,
    trackColor: Color = AppTheme.extra.line,
    thickness: Dp = Spacing.X2,
) {
    val fraction = progress.coerceIn(0f, 1f)
    Box(
        modifier.fillMaxWidth().height(thickness).background(trackColor, PillShape)
            .semantics { progressBarRangeInfo = ProgressBarRangeInfo(fraction, 0f..1f) },
    ) {
        if (fraction > 0f) {
            Box(Modifier.fillMaxSize().clip(PillShape)) {
                Box(Modifier.fillMaxWidth(fraction).height(thickness).background(color, PillShape))
            }
        }
    }
}

@Composable
internal fun InspectionSubmit(
    label: String,
    onClick: () -> Unit,
    icon: ImageVector? = null,
    enabled: Boolean = true,
    hint: String? = null,
    summary: @Composable () -> Unit = {},
) {
    val colors = MaterialTheme.colorScheme
    InventoryFooter(hint = null) {
        summary()
        PrimaryButton(
            label, onClick, enabled = enabled, icon = icon,
            containerColor = if (enabled) colors.primary else AppTheme.extra.line,
            contentColor = if (enabled) colors.onPrimary else AppTheme.extra.muted,
        )
        if (hint != null) {
            Text(
                hint,
                modifier = Modifier.fillMaxWidth().padding(vertical = Spacing.X1),
                style = MaterialTheme.typography.bodySmall,
                textAlign = TextAlign.Center,
                color = AppTheme.extra.muted,
            )
        }
    }
}

@Composable
internal fun InspectionChoice(
    title: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    selectedColor: Color = MaterialTheme.colorScheme.onSurface,
    selectedTextColor: Color = MaterialTheme.colorScheme.onPrimary,
    outlined: Boolean = true,
    height: Dp = Spacing.X8 + Spacing.X1,
    icon: ImageVector? = null,
    shape: Shape = PillShape,
    selectedOutline: Color? = null,
) {
    val colors = MaterialTheme.colorScheme
    val outline = if (selected) selectedOutline else colors.outline.takeIf { outlined }
    val stroke = if (outline != null) Modifier.border(Spacing.X1 / 3, outline, shape) else Modifier
    val tint = if (selected) selectedTextColor else colors.onSurface
    Row(
        modifier = modifier.heightIn(min = height).clip(shape).then(stroke)
            .background(if (selected) selectedColor else colors.surface)
            .selectable(selected, role = Role.RadioButton, onClick = onClick)
            .padding(horizontal = Spacing.X2, vertical = Spacing.X1),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X2, Alignment.CenterHorizontally),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) Icon(icon, null, Modifier.size(Spacing.X4), tint = tint)
        Text(title, style = MaterialTheme.typography.titleSmall, textAlign = TextAlign.Center, color = tint)
    }
}

internal fun ChangeVerdict.labelResource() = when (this) {
    ChangeVerdict.NATURAL_WEAR -> R.string.compare_verdict_wear
    ChangeVerdict.DAMAGE -> R.string.compare_verdict_damage
    ChangeVerdict.FIXED_EARLIER -> R.string.compare_verdict_fixed
    ChangeVerdict.FALSE_POSITIVE -> R.string.compare_verdict_ai_error
}

@Composable
internal fun ChangeVerdict.tint(): Color = when (this) {
    ChangeVerdict.NATURAL_WEAR -> AppTheme.extra.warning
    ChangeVerdict.DAMAGE -> MaterialTheme.colorScheme.error
    ChangeVerdict.FIXED_EARLIER -> AppTheme.extra.success
    ChangeVerdict.FALSE_POSITIVE -> AppTheme.extra.muted
}

@Composable
internal fun VerdictGrid(selected: ChangeVerdict?, onSelect: (ChangeVerdict) -> Unit) {
    Column(Modifier.fillMaxWidth().selectableGroup(), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
        ChangeVerdict.entries.chunked(2).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                row.forEach { verdict ->
                    InspectionChoice(
                        stringResource(verdict.labelResource()), selected == verdict, { onSelect(verdict) },
                        modifier = Modifier.weight(1f), selectedColor = verdict.tint(),
                    )
                }
            }
        }
    }
}

@Composable
internal fun ChangeNumber(number: Int, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Box(
        modifier.size(Spacing.X6).clip(CircleShape)
            .background(colors.error).border(Spacing.X1 / 2, colors.surface, CircleShape),
        contentAlignment = Alignment.Center,
    ) {
        Text(number.toString(), style = MaterialTheme.typography.labelMedium, color = colors.onError)
    }
}

@Composable
internal fun MarkedPhotoThumbnail(number: Int) {
    Box(Modifier.size(width = Spacing.X8 * 2, height = Spacing.X8 + Spacing.X5)) {
        PhotoPlaceholder(Modifier.matchParentSize())
        ChangeNumber(number, Modifier.offset(x = -Spacing.X3, y = -Spacing.X3))
    }
}

@Composable
internal fun PhotoHighlight(number: Int, modifier: Modifier = Modifier) {
    val color = MaterialTheme.colorScheme.error
    Box(modifier.size(width = Spacing.X8 * 2, height = Spacing.X8)) {
        Box(
            Modifier.matchParentSize().clip(MaterialTheme.shapes.small).background(color.copy(alpha = 0.12f))
                .border(Spacing.X1 / 2, color, MaterialTheme.shapes.small),
        )
        ChangeNumber(number, Modifier.offset(x = -Spacing.X2, y = -Spacing.X2))
    }
}

@Composable
internal fun PossibleChangesCard(
    count: Int,
    expanded: Boolean,
    onToggle: () -> Unit,
    showConfidence: Boolean,
    content: @Composable ColumnScope.() -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    Surface(onClick = onToggle, color = colors.surface, shape = MaterialTheme.shapes.medium) {
        Column(Modifier.fillMaxWidth().padding(Spacing.X4), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                Text(stringResource(R.string.compare_possible, count), Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                if (showConfidence) {
                    Text(stringResource(R.string.compare_possible_confidence), color = AppTheme.extra.muted, style = MaterialTheme.typography.labelSmall)
                }
                Icon(
                    if (expanded) Icons.Rounded.KeyboardArrowUp else Icons.Rounded.KeyboardArrowDown,
                    null, Modifier.size(Spacing.X4), tint = AppTheme.extra.muted,
                )
            }
            if (expanded) content()
        }
    }
}
