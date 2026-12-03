package com.example.fixsnap.feature.room

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowLeft
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ItemCondition
import com.example.fixsnap.domain.model.ReviewStatus
import com.example.fixsnap.ui.components.AppBottomBar
import com.example.fixsnap.ui.components.BottomTab
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.InventoryFooter
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.components.TimestampBadge
import com.example.fixsnap.ui.components.inventoryDashedBorder
import com.example.fixsnap.ui.components.inventoryQuantityString
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun RoomScreen(state: RoomUiState, onAction: (RoomAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    val locked = state.signedOn != null
    val review = state.review
    val menuVisible = state.menuExpanded && !locked && (review == null)
    BackHandler(enabled = menuVisible) { onAction(RoomAction.CloseMenu) }
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        RoomContent(state, onAction, menuVisible)
    }
}

@Composable
private fun RoomContent(state: RoomUiState, onAction: (RoomAction) -> Unit, menuVisible: Boolean) {
    val colors = MaterialTheme.colorScheme
    val locked = state.signedOn != null
    val review = state.review
    Box(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize()) {
            RoomHeader(state, onAction)
            Column(
                modifier = Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding).padding(bottom = Spacing.X3),
                verticalArrangement = Arrangement.spacedBy(Spacing.X2),
            ) {
                when {
                    review != null -> ReviewProgress(review, state.itemCount)
                    state.overview != null -> RoomGallery(state.overview, locked) { onAction(RoomAction.SelectPhoto(it)) }
                    !locked -> CaptureOverview { onAction(RoomAction.CaptureOverview) }
                }
                state.signedOn?.let { SignedNotice(it) }
                ItemsHeading(
                    count = state.itemCount.takeIf { review == null },
                    onAdd = if (locked) null else ({ onAction(RoomAction.AddItem) }),
                )
                if (state.items.isEmpty() && !locked && review == null) {
                    EmptyItemsHint()
                }
                state.items.chunked(2).forEach { pair ->
                    Row(
                        modifier = Modifier.height(IntrinsicSize.Min),
                        horizontalArrangement = Arrangement.spacedBy(Spacing.X4),
                    ) {
                        pair.forEach { item ->
                            RoomItemCard(
                                item, locked, review != null, { onAction(RoomAction.OpenItem(item)) },
                                Modifier.weight(1f).fillMaxHeight(),
                            )
                        }
                        if (pair.size == 1) {
                            Spacer(Modifier.weight(1f))
                        }
                    }
                }
            }
            if (review != null) {
                val remaining = (state.itemCount - review.checked).coerceAtLeast(0)
                InventoryFooter(hint = remaining.takeIf { it > 0 }?.let { inventoryQuantityString(R.array.room_unreviewed, it) }) {
                    PrimaryButton(
                        text = stringResource(R.string.room_confirm_all),
                        onClick = { onAction(RoomAction.ConfirmAll) },
                        enabled = remaining > 0,
                        icon = Icons.Rounded.Check,
                        height = Dimens.ButtonHeight,
                    )
                }
            } else {
                AppBottomBar(
                    selectedTab = BottomTab.PROPERTIES,
                    onTabSelected = { onAction(RoomAction.Tab(it)) },
                    onCameraClick = { onAction(RoomAction.Camera) },
                )
            }
        }
        if (menuVisible) {
            Box(
                Modifier.matchParentSize().clickable { onAction(RoomAction.CloseMenu) }
                    .clearAndSetSemantics {},
            )
            RoomMenu(
                onRename = { onAction(RoomAction.Rename) },
                onDelete = { onAction(RoomAction.AskDelete) },
                modifier = Modifier.align(Alignment.TopEnd).padding(top = Dimens.ButtonHeight, end = Spacing.X3),
            )
        }
        if (state.deleteConfirmationOpen && !locked && review == null) {
            AlertDialog(
                onDismissRequest = { onAction(RoomAction.CancelDelete) },
                title = { Text(stringResource(R.string.room_delete)) },
                confirmButton = {
                    TextButton(onClick = { onAction(RoomAction.Delete) }) {
                        Text(stringResource(R.string.dialog_delete), color = colors.error)
                    }
                },
                dismissButton = {
                    TextButton(onClick = { onAction(RoomAction.CancelDelete) }) {
                        Text(stringResource(R.string.dialog_cancel))
                    }
                },
            )
        }
    }
}

@Composable
private fun RoomHeader(state: RoomUiState, onAction: (RoomAction) -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconButton(onClick = { onAction(RoomAction.Back) }) {
            Icon(Icons.AutoMirrored.Rounded.KeyboardArrowLeft, stringResource(R.string.onboarding_back))
        }
        Column(
            Modifier.weight(1f).padding(vertical = Spacing.X2),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(stringResource(state.name), style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
            if (state.subtitle != null) {
                Text(stringResource(state.subtitle), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted, textAlign = TextAlign.Center)
            }
        }
        if (state.signedOn != null) {
            Box(Modifier.size(Dimens.ButtonHeight), contentAlignment = Alignment.Center) {
                Icon(Icons.Rounded.Lock, stringResource(R.string.room_locked), tint = AppTheme.extra.muted, modifier = Modifier.size(Spacing.X5))
            }
        } else {
            IconButton(onClick = { onAction(RoomAction.OpenMenu) }, enabled = state.review == null) {
                Icon(Icons.Rounded.MoreHoriz, stringResource(R.string.room_more), tint = MaterialTheme.colorScheme.onSurface)
            }
        }
    }
}

@Composable
private fun RoomGallery(overview: RoomOverview, locked: Boolean, onSelect: (Int) -> Unit) {
    val colors = MaterialTheme.colorScheme
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X3)) {
        Box(Modifier.fillMaxWidth().aspectRatio(if (locked) 358f / 200f else 358f / 228f)) {
            PhotoPlaceholder(Modifier.matchParentSize(), shape = MaterialTheme.shapes.large)
            if (!locked) {
                StatusChip(
                    stringResource(R.string.room_photo_index, overview.selectedPhoto + 1, overview.photoCount),
                    modifier = Modifier.align(Alignment.TopEnd).padding(Spacing.X3),
                    style = StatusChipStyle.OVERLAY_DARK,
                )
            }
            TimestampBadge(
                timestamp = overview.timestamp,
                modifier = Modifier.align(Alignment.BottomStart).padding(Spacing.X3),
                backgroundColor = colors.onSurface.copy(alpha = 0.72f),
                contentColor = colors.onPrimary,
            )
        }
        if (!locked && overview.photoCount > 1) {
            Row(
                modifier = Modifier.horizontalScroll(rememberScrollState()).selectableGroup(),
                horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
            ) {
                repeat(overview.photoCount) { index ->
                    val selected = index == overview.selectedPhoto
                    val description = stringResource(R.string.room_select_photo, index + 1, overview.photoCount)
                    val shape = MaterialTheme.shapes.small
                    PhotoPlaceholder(
                        modifier = Modifier.size(Spacing.X8 + Spacing.X5).clip(shape)
                            .border(Spacing.X1 / 2, if (selected) colors.primary else Color.Transparent, shape)
                            .selectable(selected, role = Role.Tab, onClick = { onSelect(index) })
                            .semantics { contentDescription = description },
                        backgroundColor = if (selected) colors.primaryContainer else AppTheme.extra.fill,
                    )
                }
            }
        }
    }
}

@Composable
private fun CaptureOverview(onCapture: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val shape = MaterialTheme.shapes.large
    Column(
        modifier = Modifier.fillMaxWidth().clip(shape).background(colors.surface)
            .inventoryDashedBorder(Spacing.X5)
            .padding(horizontal = Spacing.X4)
            .padding(top = Spacing.X8 + Spacing.X3, bottom = Spacing.X4),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(Spacing.X3),
    ) {
        IconDisc(Icons.Rounded.CameraAlt, Spacing.X8 * 2, colors.primaryContainer, colors.primary)
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(stringResource(R.string.room_take_overview), style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
            Text(stringResource(R.string.room_overview_detail), style = AppText.Text13, color = AppTheme.extra.muted, textAlign = TextAlign.Center)
        }
        Box(Modifier.widthIn(max = Spacing.X8 * 5 + Spacing.X3)) {
            PrimaryButton(text = stringResource(R.string.room_start_capture), onClick = onCapture, height = Spacing.X8 + Spacing.X2)
        }
    }
}

@Composable
private fun EmptyItemsHint() {
    Surface(color = MaterialTheme.colorScheme.surface, shape = MaterialTheme.shapes.large) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = Spacing.X4, vertical = Spacing.X5),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        ) {
            IconDisc(Icons.Rounded.AutoAwesome, Spacing.X8 + Spacing.X2, AppTheme.extra.aiLight, AppTheme.extra.ai)
            Column(verticalArrangement = Arrangement.spacedBy(Spacing.X3)) {
                Text(stringResource(R.string.room_empty_hint), style = MaterialTheme.typography.bodyMedium)
                Text(stringResource(R.string.room_empty_hint_detail), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
            }
        }
    }
}

@Composable
private fun ReviewProgress(review: RoomReview, total: Int) {
    Surface(color = MaterialTheme.colorScheme.surface, shape = MaterialTheme.shapes.medium) {
        Column(
            Modifier.fillMaxWidth().padding(Spacing.X4),
            verticalArrangement = Arrangement.spacedBy(Spacing.X2),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                Text(stringResource(R.string.room_review_progress, review.checked, total), Modifier.weight(1f), style = MaterialTheme.typography.labelLarge)
                if (review.disputed > 0) {
                    Text(
                        inventoryQuantityString(R.array.room_disputed_count, review.disputed),
                        style = AppText.Text13Strong,
                        color = MaterialTheme.colorScheme.error,
                    )
                }
            }
            val progress = if (total > 0) (review.checked.toFloat() / total).coerceIn(0f, 1f) else 0f
            LinearProgressIndicator(
                progress = { progress },
                modifier = Modifier.fillMaxWidth().height(Spacing.X2),
                trackColor = AppTheme.extra.fill,
                gapSize = Spacing.X1 * 0,
                drawStopIndicator = {},
            )
        }
    }
}

@Composable
private fun SignedNotice(date: String) {
    Surface(shape = MaterialTheme.shapes.medium, color = AppTheme.extra.successLight, contentColor = AppTheme.extra.success) {
        Row(
            Modifier.fillMaxWidth().padding(Spacing.X4),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Rounded.Lock, contentDescription = null, modifier = Modifier.size(Spacing.X5))
            Column {
                Text(stringResource(R.string.room_signed, date), style = MaterialTheme.typography.titleMedium)
                Text(stringResource(R.string.room_signed_detail), style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

@Composable
private fun ItemsHeading(count: Int?, onAdd: (() -> Unit)?) {
    Row(
        modifier = Modifier.fillMaxWidth().padding(top = Spacing.X1),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
    ) {
        Text(stringResource(R.string.room_items), style = MaterialTheme.typography.titleLarge)
        if (count != null) {
            StatusChip(count.toString(), Modifier.height(Spacing.X6), style = StatusChipStyle.NEUTRAL, backgroundColor = AppTheme.extra.line)
        }
        Spacer(Modifier.weight(1f))
        if (onAdd != null) {
            Text(
                stringResource(R.string.room_add_item),
                modifier = Modifier.clickable(role = Role.Button, onClick = onAdd).padding(vertical = Spacing.X2),
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.primary,
            )
        }
    }
}

@Composable
private fun RoomItemCard(
    item: RoomItem,
    locked: Boolean,
    showReview: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(onClick = onClick, modifier = modifier, color = MaterialTheme.colorScheme.surface, shape = MaterialTheme.shapes.medium) {
        Column(Modifier.padding(Spacing.X2), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            Box(Modifier.fillMaxWidth().aspectRatio(155f / 88f)) {
                PhotoPlaceholder(Modifier.matchParentSize(), shape = MaterialTheme.shapes.small)
                if (locked) {
                    val colors = MaterialTheme.colorScheme
                    Box(
                        Modifier.align(Alignment.TopStart).padding(Spacing.X2)
                            .size(Spacing.X6).background(colors.onSurface.copy(alpha = 0.66f), PillShape),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(Icons.Rounded.Lock, null, modifier = Modifier.size(Spacing.X3), tint = colors.onPrimary)
                    }
                }
                if (item.photoCount > 0) {
                    val description = stringResource(R.string.room_photo_count, item.photoCount)
                    StatusChip(
                        item.photoCount.toString(),
                        modifier = Modifier.align(Alignment.TopEnd).padding(Spacing.X2).height(Spacing.X5 + Spacing.X1)
                            .clearAndSetSemantics { contentDescription = description },
                        style = StatusChipStyle.OVERLAY_DARK,
                        icon = Icons.Rounded.Image,
                    )
                }
            }
            Column(Modifier.padding(start = Spacing.X1), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                Text(stringResource(item.name), style = MaterialTheme.typography.titleSmall)
                ItemConditionChip(item)
                if (showReview && item.reviewStatus != null) {
                    ReviewStatusLabel(item.reviewStatus)
                }
            }
        }
    }
}

@Composable
private fun ItemConditionChip(item: RoomItem) {
    val (label, style) = when (item.condition) {
        ItemCondition.EXCELLENT -> R.string.room_condition_excellent to StatusChipStyle.GOOD
        ItemCondition.GOOD -> R.string.uikit_status_good to StatusChipStyle.GOOD
        ItemCondition.WORN -> R.string.room_condition_worn to StatusChipStyle.WORN
        ItemCondition.DAMAGED -> R.string.room_condition_damaged to StatusChipStyle.DAMAGED
        ItemCondition.NOT_WORKING -> R.string.room_condition_not_working to StatusChipStyle.DAMAGED
        ItemCondition.MISSING -> R.string.room_condition_missing to StatusChipStyle.NEUTRAL
    }
    StatusChip(
        stringResource(item.defect ?: label),
        modifier = Modifier.height(Spacing.X5),
        style = if (item.defect != null) StatusChipStyle.WORN else style,
    )
}

@Composable
private fun ReviewStatusLabel(status: ReviewStatus) {
    val (label, icon, color) = when (status) {
        ReviewStatus.PENDING -> Triple(R.string.room_review_pending, Icons.Rounded.AccessTime, AppTheme.extra.muted)
        ReviewStatus.CONFIRMED -> Triple(R.string.room_review_confirmed, Icons.Rounded.Check, AppTheme.extra.success)
        ReviewStatus.DISPUTED -> Triple(R.string.room_review_disputed, Icons.Rounded.WarningAmber, MaterialTheme.colorScheme.error)
        ReviewStatus.DISAGREEMENT -> Triple(R.string.room_review_disagreement, Icons.Rounded.WarningAmber, AppTheme.extra.warning)
        ReviewStatus.ADDED_BY_TENANT -> Triple(R.string.room_review_added, Icons.Rounded.PersonOutline, MaterialTheme.colorScheme.primary)
    }
    Row(
        modifier = Modifier.padding(top = Spacing.X1),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X1),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, null, modifier = Modifier.size(Spacing.X3), tint = color)
        Text(stringResource(label), style = MaterialTheme.typography.labelSmall, color = color)
    }
}

@Composable
private fun RoomMenu(onRename: () -> Unit, onDelete: () -> Unit, modifier: Modifier = Modifier) {
    val title = stringResource(R.string.room_more)
    Surface(
        modifier = modifier.semantics { paneTitle = title },
        shape = MaterialTheme.shapes.medium,
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(Spacing.X1 / 4, AppTheme.extra.line),
        shadowElevation = Spacing.X1,
    ) {
        Column(Modifier.width(IntrinsicSize.Max).padding(horizontal = Spacing.X3, vertical = Spacing.X1)) {
            RoomMenuRow(Icons.Rounded.Edit, stringResource(R.string.room_rename), MaterialTheme.colorScheme.onSurface, onRename)
            HorizontalDivider(color = AppTheme.extra.fill)
            RoomMenuRow(Icons.Rounded.DeleteOutline, stringResource(R.string.room_delete), MaterialTheme.colorScheme.error, onDelete)
        }
    }
}

@Composable
private fun RoomMenuRow(icon: ImageVector, label: String, color: Color, onClick: () -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight).clickable(onClick = onClick),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, null, modifier = Modifier.size(Spacing.X4), tint = color)
        Text(label, style = MaterialTheme.typography.bodyMedium, color = color)
    }
}

@Preview(name = "04 · Опись", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun RoomInventoryPreview() {
    FixsnapTheme { RoomScreen(RoomPreviewData.Inventory, {}) }
}

@Preview(name = "n04b · Проверка", widthDp = 390, heightDp = 856, showBackground = true)
@Composable
private fun RoomTenantReviewPreview() {
    FixsnapTheme { RoomScreen(RoomPreviewData.TenantReview, {}) }
}

@Preview(name = "n04c · Пустая комната", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun RoomEmptyMenuPreview() {
    FixsnapTheme { RoomScreen(RoomPreviewData.Empty, {}) }
}

@Preview(name = "n04d · После подписи", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun RoomSignedPreview() {
    FixsnapTheme { RoomScreen(RoomPreviewData.Signed, {}) }
}
