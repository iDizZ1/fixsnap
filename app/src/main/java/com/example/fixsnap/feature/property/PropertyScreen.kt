package com.example.fixsnap.feature.property

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowLeft
import androidx.compose.material.icons.rounded.*
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.VerticalDivider
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role as SemanticsRole
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ContractStatus
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.ui.components.Avatar
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.InventoryFooter
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.SecondaryButton
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.components.inventoryDashedBorder
import com.example.fixsnap.ui.components.inventoryQuantityString
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun PropertyScreen(
    state: PropertyUiState,
    onAction: (PropertyAction) -> Unit,
    modifier: Modifier = Modifier,
) {
    val menuVisible = state.ownerMenuOpen && state.role == Role.OWNER
    BackHandler(enabled = menuVisible) { onAction(PropertyAction.CloseOwnerMenu) }
    val colors = MaterialTheme.colorScheme
    Box(modifier.fillMaxSize().background(colors.background)) {
        Column(Modifier.fillMaxSize()) {
            Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())) {
                PropertyHeader(state, onAction)
                Column(
                    modifier = Modifier.fillMaxWidth()
                        .padding(horizontal = Dimens.ScreenPadding)
                        .padding(bottom = Spacing.X6),
                    verticalArrangement = Arrangement.spacedBy(Spacing.X3),
                ) {
                    PropertyParticipants(state) { onAction(PropertyAction.InviteTenant) }
                    PropertyTabs(state) { onAction(PropertyAction.SelectTab(it)) }
                    if (state.activeTab == PropertyTab.HISTORY) {
                        PropertyHistory(state.history)
                    } else {
                        PropertyInventory(state, onAction)
                    }
                }
            }
            val action = primaryAction(state.status, state.role)
            if (action != null) {
                val hint = if (action == PropertyPrimaryAction.CONTINUE_INVENTORY) {
                    stringResource(R.string.property_review_hint)
                } else {
                    null
                }
                InventoryFooter(hint) {
                    PropertyActionButton(action, state.disputes) { onAction(PropertyAction.Primary(action)) }
                }
            }
        }
        if (menuVisible) {
            OwnerMenuSheet(
                address = state.address,
                canDelete = state.status == ContractStatus.DRAFT_INVENTORY,
                onDismiss = { onAction(PropertyAction.CloseOwnerMenu) },
                onSelect = { onAction(PropertyAction.OwnerMenu(it)) },
            )
        }
    }
}

@Composable
private fun PropertyHeader(state: PropertyUiState, onAction: (PropertyAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    Box(Modifier.fillMaxWidth().height(Spacing.X8 * 7)) {
        PhotoPlaceholder(
            modifier = Modifier.matchParentSize(),
            shape = RectangleShape,
            backgroundColor = colors.primaryContainer,
        )
        Box(
            Modifier.matchParentSize().background(
                Brush.verticalGradient(
                    0.3f to Color.Transparent,
                    1f to colors.onSurface.copy(alpha = 0.84f),
                ),
            ),
        )
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = Spacing.X4, vertical = Spacing.X2),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(Spacing.X1),
        ) {
            HeaderButton(Icons.AutoMirrored.Rounded.KeyboardArrowLeft, stringResource(R.string.onboarding_back)) {
                onAction(PropertyAction.Back)
            }
            Spacer(Modifier.weight(1f))
            HeaderButton(Icons.Rounded.IosShare, stringResource(R.string.property_share)) { onAction(PropertyAction.Share) }
            if (state.role == Role.OWNER) {
                HeaderButton(Icons.Rounded.MoreHoriz, stringResource(R.string.property_owner_actions)) {
                    onAction(PropertyAction.OpenOwnerMenu)
                }
            }
        }
        Column(
            modifier = Modifier.align(Alignment.BottomStart)
                .padding(start = Spacing.X5, end = Spacing.X5, bottom = Spacing.X8),
            verticalArrangement = Arrangement.spacedBy(Spacing.X1),
        ) {
            Text(stringResource(state.address), style = MaterialTheme.typography.headlineMedium, color = colors.onPrimary)
            Text(stringResource(state.details), style = AppText.Text13, color = colors.onPrimary.copy(alpha = 0.9f))
        }
        Spacer(
            Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(Spacing.X5)
                .background(colors.background, RoundedCornerShape(topStart = Spacing.X6, topEnd = Spacing.X6)),
        )
    }
}

@Composable
private fun HeaderButton(icon: ImageVector, label: String, onClick: () -> Unit) {
    IconButton(
        onClick = onClick,
        modifier = Modifier.size(Dimens.ButtonHeight)
            .background(MaterialTheme.colorScheme.surface.copy(alpha = 0.92f), CircleShape),
    ) {
        Icon(icon, contentDescription = label, tint = MaterialTheme.colorScheme.onSurface)
    }
}

@Composable
private fun PropertyParticipants(state: PropertyUiState, onInvite: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Surface(shape = MaterialTheme.shapes.large, color = colors.surface) {
        Row(
            modifier = Modifier.fillMaxWidth().heightIn(min = Spacing.X8 * 2).padding(Spacing.X3),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        ) {
            Participant(
                state.owner,
                if (state.role == Role.OWNER) R.string.property_owner_you else R.string.property_owner,
                Role.OWNER,
                Modifier.weight(1f),
            )
            if (state.tenant != null || state.role == Role.OWNER) {
                VerticalDivider(Modifier.height(Spacing.X8 + Spacing.X2), color = AppTheme.extra.line)
            }
            if (state.tenant != null) {
                Participant(
                    state.tenant,
                    if (state.role == Role.TENANT) R.string.property_tenant_you else R.string.property_tenant,
                    Role.TENANT,
                    Modifier.weight(1f),
                )
            } else if (state.role == Role.OWNER) {
                Row(
                    modifier = Modifier.weight(1f).clip(MaterialTheme.shapes.small).clickable(onClick = onInvite),
                    horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    IconDisc(Icons.Rounded.PersonAddAlt, Spacing.X8, colors.primaryContainer, colors.primary)
                    Column {
                        Text(stringResource(R.string.property_invite_title), style = MaterialTheme.typography.titleSmall, color = colors.primary)
                        Text(stringResource(R.string.property_invite_detail), style = AppText.Text13, color = colors.primary)
                    }
                }
            }
        }
    }
}

@Composable
private fun Participant(participant: PropertyParticipant, label: Int, role: Role, modifier: Modifier = Modifier) {
    Row(modifier, horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
        Avatar(
            initials = stringResource(participant.initials),
            size = Spacing.X8,
            backgroundColor = if (role == Role.OWNER) MaterialTheme.colorScheme.primary else AppTheme.extra.ai,
        )
        Column {
            Text(stringResource(participant.name), style = MaterialTheme.typography.titleSmall)
            Text(stringResource(label), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
    }
}

@Composable
private fun PropertyTabs(state: PropertyUiState, onSelect: (PropertyTab) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val tabs = PropertyTab.entries.filter { it != PropertyTab.REQUESTS || state.requestCount != null }
    Row(
        Modifier.fillMaxWidth().clip(MaterialTheme.shapes.small)
            .background(AppTheme.extra.line).selectableGroup().padding(Spacing.X1),
    ) {
        tabs.forEach { tab ->
            val label = when (tab) {
                PropertyTab.INVENTORY -> stringResource(R.string.property_inventory)
                PropertyTab.ACTS -> countedTab(R.string.nav_acts, state.actCount)
                PropertyTab.REQUESTS -> countedTab(R.string.property_requests, state.requestCount ?: 0)
                PropertyTab.HISTORY -> stringResource(R.string.property_history)
            }
            val selected = tab == state.activeTab
            Box(
                modifier = Modifier.weight(1f).heightIn(min = Spacing.X8)
                    .clip(MaterialTheme.shapes.extraSmall)
                    .background(if (selected) colors.surface else Color.Transparent)
                    .selectable(selected, role = SemanticsRole.Tab, onClick = { onSelect(tab) }),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    label,
                    style = if (selected) AppText.Text13Strong else AppText.Text13,
                    color = if (selected) colors.onSurface else AppTheme.extra.muted,
                    textAlign = TextAlign.Center,
                )
            }
        }
    }
}

@Composable
private fun countedTab(label: Int, count: Int): String {
    val text = stringResource(label)
    return if (count == 0) text else stringResource(R.string.property_tab_count, text, count)
}

@Composable
private fun PropertyInventory(state: PropertyUiState, onAction: (PropertyAction) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Text(
            stringResource(
                R.string.property_inventory_summary,
                inventoryQuantityString(R.array.property_room_count, state.roomCount),
                inventoryQuantityString(R.array.property_item_count, state.itemCount),
                state.photoCount,
            ),
            modifier = Modifier.padding(top = Spacing.X1, bottom = Spacing.X1),
            style = AppText.Text13,
            color = AppTheme.extra.muted,
        )
        state.rooms.forEach { room -> PropertyRoomCard(room) { onAction(PropertyAction.OpenRoom(room)) } }
        if (!state.inventorySigned && state.role == Role.OWNER) {
            AddRoomButton { onAction(PropertyAction.AddRoom) }
        }
    }
}

@Composable
private fun PropertyRoomCard(room: PropertyRoom, onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Surface(onClick = onClick, shape = MaterialTheme.shapes.medium, color = colors.surface) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = Spacing.X3, vertical = Spacing.X2),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (room.badge == PropertyRoomBadge.NoPhotos) {
                Box(
                    modifier = Modifier.size(Spacing.X8 + Spacing.X3).clip(MaterialTheme.shapes.small)
                        .background(colors.background).inventoryDashedBorder(Spacing.X3),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Icons.Rounded.CameraAlt, null, tint = AppTheme.extra.muted)
                }
            } else {
                PhotoPlaceholder(Modifier.size(Spacing.X8 + Spacing.X3))
            }
            Column(Modifier.weight(1f)) {
                Text(stringResource(room.name), style = MaterialTheme.typography.labelLarge)
                val detail = when (val badge = room.badge) {
                    PropertyRoomBadge.NoPhotos -> stringResource(R.string.property_room_take_overview)
                    is PropertyRoomBadge.Progress -> stringResource(R.string.property_room_progress_items, badge.captured, badge.total)
                    else -> stringResource(
                        R.string.property_room_summary,
                        inventoryQuantityString(R.array.property_item_count, room.items),
                        room.photos,
                    )
                }
                Text(detail, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
            }
            RoomBadge(room.badge)
        }
    }
}

@Composable
private fun RoomBadge(badge: PropertyRoomBadge, compactProgress: Boolean = true) {
    val colors = MaterialTheme.colorScheme
    when (badge) {
        PropertyRoomBadge.Complete -> IconDisc(Icons.Rounded.Check, Spacing.X6, AppTheme.extra.successLight, AppTheme.extra.success)
        PropertyRoomBadge.Problem -> StatusChip(stringResource(R.string.property_room_problem), style = StatusChipStyle.DAMAGED)
        PropertyRoomBadge.NoPhotos -> StatusChip(stringResource(R.string.property_room_no_photos), style = StatusChipStyle.NEUTRAL)
        is PropertyRoomBadge.Changes -> StatusChip(
            inventoryQuantityString(R.array.property_room_changes, badge.count),
            style = StatusChipStyle.AI,
        )
        is PropertyRoomBadge.Disputed -> StatusChip(
            stringResource(R.string.property_room_disputed, badge.count),
            style = StatusChipStyle.WORN,
            icon = Icons.Rounded.WarningAmber,
        )
        is PropertyRoomBadge.Progress -> StatusChip(
            stringResource(
                if (compactProgress) R.string.property_room_progress else R.string.property_room_progress_items,
                badge.captured,
                badge.total,
            ),
            backgroundColor = colors.primaryContainer,
            textColor = colors.primary,
        )
    }
}

@Composable
private fun AddRoomButton(onClick: () -> Unit) {
    val primary = MaterialTheme.colorScheme.primary
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeightLarge)
            .clip(MaterialTheme.shapes.medium).inventoryDashedBorder(Spacing.X4)
            .clickable(role = SemanticsRole.Button, onClick = onClick),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(Spacing.X2, Alignment.CenterHorizontally),
    ) {
        Icon(Icons.Rounded.Add, null, tint = primary)
        Text(stringResource(R.string.property_room_add), style = MaterialTheme.typography.labelLarge, color = primary)
    }
}

@Composable
private fun PropertyHistory(groups: List<PropertyHistoryGroup>) {
    groups.forEach { group ->
        Text(group.date ?: stringResource(R.string.property_today), style = AppText.Text13Strong, color = AppTheme.extra.muted)
        Surface(shape = MaterialTheme.shapes.medium, color = MaterialTheme.colorScheme.surface) {
            Column(Modifier.fillMaxWidth().padding(horizontal = Spacing.X4)) {
                group.events.forEachIndexed { index, event ->
                    HistoryEvent(event)
                    if (index < group.events.lastIndex) {
                        HorizontalDivider(Modifier.padding(start = Spacing.X8 + Spacing.X3), color = AppTheme.extra.fill)
                    }
                }
            }
        }
    }
}

@Composable
private fun HistoryEvent(event: PropertyHistoryEvent) {
    val colors = MaterialTheme.colorScheme
    val (icon, tint) = when (event.kind) {
        PropertyHistoryKind.COMPARISON -> Icons.Rounded.AutoAwesome to AppTheme.extra.ai
        PropertyHistoryKind.URGENT -> Icons.Rounded.WarningAmber to colors.error
        PropertyHistoryKind.CHECKOUT -> Icons.Rounded.AccessTime to AppTheme.extra.warning
        PropertyHistoryKind.REQUEST -> Icons.Rounded.Build to colors.primary
        PropertyHistoryKind.INSPECTION -> Icons.Rounded.CameraAlt to colors.primary
        PropertyHistoryKind.SIGNATURE -> Icons.Rounded.Lock to AppTheme.extra.success
        PropertyHistoryKind.EDIT -> Icons.Rounded.Edit to AppTheme.extra.warning
        PropertyHistoryKind.REVIEW -> Icons.Rounded.Description to colors.onSurface
    }
    Row(
        modifier = Modifier.fillMaxWidth().padding(vertical = Spacing.X3),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconDisc(icon, Spacing.X8, colors.background, tint)
        Column(Modifier.weight(1f)) {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                Text(stringResource(event.title), Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                Text(event.time, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
            }
            Text(stringResource(event.details), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
    }
}

@Composable
private fun PropertyActionButton(action: PropertyPrimaryAction, disputes: Int, onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val label = when (action) {
        PropertyPrimaryAction.CONTINUE_INVENTORY -> stringResource(R.string.properties_camera_inventory)
        PropertyPrimaryAction.INVITE_TENANT -> stringResource(R.string.property_invite)
        PropertyPrimaryAction.SEND_FOR_REVIEW -> stringResource(R.string.property_send_for_review)
        PropertyPrimaryAction.REMIND_TENANT -> stringResource(R.string.property_remind_tenant)
        PropertyPrimaryAction.REVIEW_INVENTORY -> stringResource(R.string.property_review_inventory)
        PropertyPrimaryAction.RESOLVE_DISPUTES -> stringResource(R.string.property_resolve_disputes, disputes)
        PropertyPrimaryAction.WAIT_FOR_OWNER -> stringResource(R.string.property_wait_for_owner)
        PropertyPrimaryAction.SIGN_CHECKIN -> stringResource(R.string.property_sign_checkin)
        PropertyPrimaryAction.COMPARE -> stringResource(R.string.property_compare)
        PropertyPrimaryAction.REPORT_PROBLEM -> stringResource(R.string.properties_camera_problem)
        PropertyPrimaryAction.START_CHECKOUT -> stringResource(R.string.property_start_checkout)
        PropertyPrimaryAction.OPEN_CHECKOUT_ACT -> stringResource(R.string.property_open_checkout_act)
        PropertyPrimaryAction.DOWNLOAD_CHECKOUT_ACT -> stringResource(R.string.property_download_checkout_act)
    }
    if (action == PropertyPrimaryAction.REMIND_TENANT || action == PropertyPrimaryAction.DOWNLOAD_CHECKOUT_ACT) {
        SecondaryButton(label, onClick, Modifier.fillMaxWidth())
    } else {
        val container = when (action) {
            PropertyPrimaryAction.CONTINUE_INVENTORY, PropertyPrimaryAction.INVITE_TENANT,
            PropertyPrimaryAction.COMPARE, PropertyPrimaryAction.REPORT_PROBLEM -> colors.onSurface
            PropertyPrimaryAction.WAIT_FOR_OWNER -> AppTheme.extra.line
            else -> colors.primary
        }
        val icon = when (action) {
            PropertyPrimaryAction.COMPARE -> Icons.Rounded.Compare
            PropertyPrimaryAction.CONTINUE_INVENTORY, PropertyPrimaryAction.START_CHECKOUT -> Icons.Rounded.CameraAlt
            else -> null
        }
        val waiting = action == PropertyPrimaryAction.WAIT_FOR_OWNER
        PrimaryButton(
            label, onClick, enabled = !waiting, height = Dimens.ButtonHeight,
            containerColor = container, contentColor = if (waiting) colors.onSurface else colors.onPrimary,
            icon = icon,
        )
    }
}

@Preview(name = "03 · Объект", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun PropertyActivePreview() {
    FixsnapTheme { PropertyScreen(PropertyPreviewData.Active, {}) }
}

@Preview(name = "n03b · Черновик", widthDp = 390, heightDp = 1026, showBackground = true)
@Composable
private fun PropertyDraftPreview() {
    FixsnapTheme { PropertyScreen(PropertyPreviewData.Draft, {}) }
}

@Preview(name = "n03c · История", widthDp = 390, heightDp = 1086, showBackground = true)
@Composable
private fun PropertyCheckoutPreview() {
    FixsnapTheme { PropertyScreen(PropertyPreviewData.Checkout, {}) }
}

@Preview(name = "n03d · Меню владельца", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun PropertyOwnerMenuPreview() {
    FixsnapTheme { PropertyScreen(PropertyPreviewData.OwnerMenu, {}) }
}

@Preview(name = "n03k · Компоненты карточки", widthDp = 390, heightDp = 1020, showBackground = true)
@Composable
private fun PropertyComponentsPreview() {
    FixsnapTheme {
        Column(
            Modifier.background(MaterialTheme.colorScheme.background).padding(Spacing.X4),
            verticalArrangement = Arrangement.spacedBy(Spacing.X2),
        ) {
            PropertyParticipants(PropertyPreviewData.Active, {})
            PropertyParticipants(PropertyPreviewData.Draft, {})
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                RoomBadge(PropertyRoomBadge.Changes(3))
                RoomBadge(PropertyRoomBadge.Problem)
                RoomBadge(PropertyRoomBadge.Disputed(2))
            }
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                RoomBadge(PropertyRoomBadge.Progress(3, 8), compactProgress = false)
                RoomBadge(PropertyRoomBadge.NoPhotos)
                RoomBadge(PropertyRoomBadge.Complete)
            }
            AddRoomButton {}
            ContractStatus.entries.forEach { status ->
                Role.entries.mapNotNull { role -> primaryAction(status, role) }.distinct().forEach { action ->
                    PropertyActionButton(action, disputes = 2, onClick = {})
                }
            }
        }
    }
}
