package com.example.fixsnap.feature.compare

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.Orientation
import androidx.compose.foundation.gestures.draggable
import androidx.compose.foundation.gestures.rememberDraggableState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.CompareArrows
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.BiasAlignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.progressBarRangeInfo
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.setProgress
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.PhotoHighlight
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
internal fun ComparisonPhotos(content: CompareContent.Overview, onAction: (CompareAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X1)) {
        ComparisonDate(if (content.reversed) content.after else content.before, content.reversed, Modifier.weight(1f))
        Box(
            Modifier.size(Spacing.X8).clip(CircleShape).background(colors.surface)
                .clickable(role = Role.Button) { onAction(CompareAction.SwapPhotos) },
            contentAlignment = Alignment.Center,
        ) {
            Icon(Icons.AutoMirrored.Rounded.CompareArrows, stringResource(R.string.compare_swap), tint = AppTheme.extra.muted)
        }
        ComparisonDate(if (content.reversed) content.before else content.after, !content.reversed, Modifier.weight(1f))
    }
    Row(
        Modifier.fillMaxWidth().selectableGroup().clip(MaterialTheme.shapes.medium).background(AppTheme.extra.line).padding(Spacing.X1),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X1),
    ) {
        PhotoCompareMode.entries.forEach { mode ->
            val label = when (mode) {
                PhotoCompareMode.SLIDER -> R.string.compare_slider
                PhotoCompareMode.SIDE_BY_SIDE -> R.string.compare_side_by_side
                PhotoCompareMode.CHANGES_ONLY -> R.string.compare_only_changes
            }
            val selected = content.mode == mode
            Box(
                modifier = Modifier.weight(if (mode == PhotoCompareMode.CHANGES_ONLY) 1.22f else 1f)
                    .heightIn(min = Spacing.X8).clip(MaterialTheme.shapes.small)
                    .background(if (selected) colors.surface else Color.Transparent)
                    .selectable(selected, role = Role.Tab, onClick = { onAction(CompareAction.SelectMode(mode)) })
                    .padding(horizontal = Spacing.X1, vertical = Spacing.X1),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    stringResource(label), style = if (selected) AppText.Text13Strong else AppText.Text13,
                    color = if (selected) colors.onSurface else AppTheme.extra.muted,
                )
            }
        }
    }
    if (content.mode == PhotoCompareMode.SLIDER) {
        PhotoSlider(content.split, content.reversed) { onAction(CompareAction.ChangeSplit(it)) }
    } else {
        Row(
            Modifier.fillMaxWidth().aspectRatio(358f / 240f).clip(MaterialTheme.shapes.large),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X1),
        ) {
            if (content.mode == PhotoCompareMode.SIDE_BY_SIDE) {
                Box(Modifier.weight(1f).fillMaxHeight()) {
                    PhotoLayer(after = content.reversed)
                    PhotoLabel(content.reversed, Modifier.align(Alignment.TopStart).padding(Spacing.X2))
                }
            }
            Box(Modifier.weight(1f).fillMaxHeight()) {
                val after = content.mode == PhotoCompareMode.CHANGES_ONLY || !content.reversed
                PhotoLayer(after)
                PhotoLabel(after, Modifier.align(Alignment.TopEnd).padding(Spacing.X2))
            }
        }
    }
}

@Composable
private fun ComparisonDate(date: String, after: Boolean, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Surface(
        modifier, shape = MaterialTheme.shapes.medium,
        color = if (after) colors.primaryContainer else colors.surface,
        contentColor = if (after) colors.primary else colors.onSurface,
    ) {
        Column(Modifier.padding(horizontal = Spacing.X3, vertical = Spacing.X2)) {
            Text(
                stringResource(if (after) R.string.compare_after_check else R.string.compare_before_move_in),
                style = AppText.Overline,
                color = if (after) colors.primary else AppTheme.extra.muted,
            )
            Text(date, style = MaterialTheme.typography.titleMedium)
        }
    }
}

@Composable
private fun PhotoSlider(split: Float, reversed: Boolean, onSplit: (Float) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val label = stringResource(R.string.compare_slider)
    BoxWithConstraints(Modifier.fillMaxWidth().aspectRatio(358f / 240f).clip(MaterialTheme.shapes.large)) {
        val width = maxWidth
        val pixels = with(LocalDensity.current) { width.toPx() }
        val drag = rememberDraggableState { delta ->
            if (pixels > 0f) onSplit((split + delta / pixels).coerceIn(0f, 1f))
        }
        Box(
            Modifier.matchParentSize().draggable(drag, Orientation.Horizontal).semantics {
                contentDescription = label
                progressBarRangeInfo = ProgressBarRangeInfo(split, 0f..1f)
                setProgress { target ->
                    onSplit(target.coerceIn(0f, 1f))
                    true
                }
            },
        ) {
            Box(Modifier.matchParentSize().drawWithContent { clipRect(right = size.width * split) { this@drawWithContent.drawContent() } }) {
                PhotoLayer(after = reversed)
            }
            Box(Modifier.matchParentSize().drawWithContent { clipRect(left = size.width * split) { this@drawWithContent.drawContent() } }) {
                PhotoLayer(after = !reversed)
            }
            PhotoLabel(reversed, Modifier.align(Alignment.TopStart).padding(Spacing.X3))
            PhotoLabel(!reversed, Modifier.align(Alignment.TopEnd).padding(Spacing.X3))
            Box(
                Modifier.align(Alignment.CenterStart).offset(x = width * split - Spacing.X1 / 2)
                    .fillMaxHeight().width(Spacing.X1).background(colors.surface),
            )
            Box(
                Modifier.align(Alignment.CenterStart).offset(x = width * split - Spacing.X4)
                    .size(Spacing.X8).background(colors.surface, CircleShape),
                contentAlignment = Alignment.Center,
            ) { Icon(Icons.AutoMirrored.Rounded.CompareArrows, null) }
        }
    }
}

@Composable
private fun BoxScope.PhotoLayer(after: Boolean) {
    val colors = MaterialTheme.colorScheme
    PhotoPlaceholder(
        Modifier.matchParentSize(), shape = RectangleShape,
        backgroundColor = if (after) colors.primaryContainer else colors.surfaceVariant,
    )
    if (after) {
        PhotoHighlight(1, Modifier.align(BiasAlignment(0.05f, -0.70f)))
        PhotoHighlight(2, Modifier.align(BiasAlignment(-0.10f, 0.16f)))
        PhotoHighlight(3, Modifier.align(BiasAlignment(0.63f, 0.72f)))
    }
}

@Composable
private fun PhotoLabel(after: Boolean, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    StatusChip(
        stringResource(if (after) R.string.compare_after else R.string.compare_before),
        modifier = modifier, backgroundColor = if (after) colors.primary else colors.onSurface, textColor = colors.onPrimary,
    )
}
