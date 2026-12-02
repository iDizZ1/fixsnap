package com.example.fixsnap.feature.properties

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.Archive
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.ExpandLess
import androidx.compose.material.icons.rounded.ExpandMore
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.NotificationsNone
import androidx.compose.material.icons.rounded.PersonAdd
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material.icons.rounded.Visibility
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material.icons.rounded.WaterDrop
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.OutlinedButton
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.Dp
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ContractStatus
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.ui.components.ActionCardRow
import com.example.fixsnap.ui.components.AppBottomBar
import com.example.fixsnap.ui.components.Avatar
import com.example.fixsnap.ui.components.BottomTab
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.SecondaryButton
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun PropertiesScreen(state: PropertiesUiState, onAction: (PropertiesAction) -> Unit, modifier: Modifier = Modifier) {
    BackHandler(enabled = state.cameraOpen) { onAction(PropertiesAction.CloseCamera) }
    BoxWithConstraints(modifier.fillMaxSize()) {
        Scaffold(
            containerColor = MaterialTheme.colorScheme.background,
            bottomBar = { AppBottomBar(BottomTab.PROPERTIES, { onAction(PropertiesAction.Tab(it)) }, { onAction(PropertiesAction.Camera) }) },
        ) { padding ->
            Column(
                Modifier.fillMaxSize().padding(padding).verticalScroll(rememberScrollState()).padding(Dimens.ScreenPadding),
                verticalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                PropertiesHeader(state, onAction)
                if (state.empty) {
                    EmptyProperties(onAction)
                } else {
                    Filters(state, onAction)
                    val featured = state.featured?.takeIf { state.filter == null || it.role == state.filter }
                    if (featured != null) PropertyCard(featured, featured = true, showRole = false, onAction)
                    if (!state.catalog) Attention(state, onAction)
                    state.cards.filter { state.filter == null || it.role == state.filter }.forEach {
                        PropertyCard(it, featured = false, showRole = state.catalog || state.filter != null, onAction)
                    }
                    if (state.catalog) {
                        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                            CatalogButton(stringResource(R.string.properties_add), Icons.Rounded.Add, { onAction(PropertiesAction.Add) }, Modifier.weight(1f))
                            CatalogButton(stringResource(R.string.properties_code_short), Icons.Rounded.PersonAdd, { onAction(PropertiesAction.Invite) }, Modifier.weight(1f))
                        }
                        Attention(state, onAction)
                        state.archived?.let { archived ->
                            Surface(onClick = { onAction(PropertiesAction.Archive) }, shape = AppShapes.medium,
                                border = BorderStroke(Spacing.X1 / 4, AppTheme.extra.line)) {
                                Row(Modifier.fillMaxWidth().padding(Spacing.X4), horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                                    Icon(Icons.Rounded.Archive, null, tint = AppTheme.extra.muted)
                                    Text(stringResource(R.string.properties_archive), style = MaterialTheme.typography.titleMedium)
                                    Text(stringResource(R.string.properties_archive_count), Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
                                    Icon(if (state.archiveExpanded) Icons.Rounded.ExpandLess else Icons.Rounded.ExpandMore, null, tint = AppTheme.extra.muted)
                                }
                            }
                            if (state.archiveExpanded) PropertyCard(archived, featured = false, showRole = true, onAction)
                        }
                    }
                }
            }
        }
        if (state.cameraOpen) CameraActionSheet(onAction, maxHeight * .62f)
    }
}

@Composable
private fun PropertiesHeader(state: PropertiesUiState, onAction: (PropertiesAction) -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X1)) {
        Column(Modifier.weight(1f)) {
            Text(if (state.empty) stringResource(R.string.properties_welcome) else stringResource(R.string.properties_greeting), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
            Text(stringResource(R.string.properties_title), style = MaterialTheme.typography.headlineLarge, color = MaterialTheme.colorScheme.onBackground)
        }
        if (state.catalog) {
            IconButton(onClick = { onAction(PropertiesAction.Add) }, modifier = Modifier.background(MaterialTheme.colorScheme.primary, CircleShape)) {
                Icon(Icons.Rounded.Add, stringResource(R.string.properties_add), tint = MaterialTheme.colorScheme.onPrimary)
            }
        }
        IconButton(onClick = { onAction(PropertiesAction.Notifications) }, modifier = Modifier.background(MaterialTheme.colorScheme.surface, CircleShape)) {
            Box {
                Icon(Icons.Rounded.NotificationsNone, stringResource(R.string.navigation_notifications))
                if (!state.empty) Spacer(Modifier.align(Alignment.TopEnd).size(Spacing.X2).background(MaterialTheme.colorScheme.error, CircleShape))
            }
        }
    }
}

@Composable
private fun Filters(state: PropertiesUiState, onAction: (PropertiesAction) -> Unit) {
    val properties = listOfNotNull(state.featured) + state.cards
    Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        listOf(null, Role.OWNER, Role.TENANT).forEach { role ->
            val selected = state.filter == role
            val label = when (role) {
                null -> R.string.properties_filter_all
                Role.OWNER -> R.string.properties_filter_owner
                Role.TENANT -> R.string.properties_filter_tenant
            }
            Surface(
                onClick = { onAction(PropertiesAction.Filter(role)) },
                shape = PillShape,
                color = if (selected) MaterialTheme.colorScheme.onBackground else MaterialTheme.colorScheme.surface,
                contentColor = if (selected) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.onSurface,
            ) {
                Text(stringResource(label, properties.count { role == null || it.role == role }),
                    Modifier.padding(horizontal = Spacing.X3, vertical = Spacing.X2), style = MaterialTheme.typography.titleSmall)
            }
        }
    }
}

@Composable
private fun PropertyCard(card: PropertyCardData, featured: Boolean, showRole: Boolean, onAction: (PropertiesAction) -> Unit) {
    Surface(onClick = { onAction(PropertiesAction.Open(card.status)) }, modifier = Modifier.fillMaxWidth(), shape = AppShapes.large) {
        if (featured) {
            Column(Modifier.padding(Spacing.X3), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                PhotoPlaceholder(Modifier.fillMaxWidth().aspectRatio(2.55f), shape = AppShapes.medium) {
                    Box(Modifier.fillMaxSize().padding(Spacing.X2)) {
                        StatusChip(stringResource(R.string.properties_signed), icon = Icons.Rounded.Check,
                            backgroundColor = AppTheme.extra.success, textColor = MaterialTheme.colorScheme.surface)
                    }
                }
                Text(stringResource(card.address), style = MaterialTheme.typography.titleLarge)
                Text(stringResource(card.detail), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
                HorizontalDivider(color = AppTheme.extra.line)
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                    Box {
                        Avatar(stringResource(R.string.uikit_owner_initials), size = Dimens.ChipHeight)
                        Avatar(stringResource(R.string.uikit_tenant_initials), Modifier.padding(start = Spacing.X5), size = Dimens.ChipHeight, backgroundColor = AppTheme.extra.ai)
                    }
                    Text(stringResource(R.string.properties_participants), Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
                    Text(stringResource(R.string.properties_items), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                }
            }
        } else {
            Row(Modifier.padding(Spacing.X3), horizontalArrangement = Arrangement.spacedBy(Spacing.X3), verticalAlignment = Alignment.CenterVertically) {
                PhotoPlaceholder(Modifier.size(if (showRole) Spacing.X6 * 3 + Spacing.X1 else Spacing.X4 * 5))
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                        Text(stringResource(card.address), Modifier.weight(1f), style = MaterialTheme.typography.titleMedium)
                        if (showRole) StatusChip(if (card.role == Role.OWNER) stringResource(R.string.properties_owner) else stringResource(R.string.properties_tenant), style = StatusChipStyle.NEUTRAL)
                    }
                    Text(stringResource(card.detail), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                    val progress = card.progress
                    if (progress != null) {
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                            LinearProgressIndicator(progress = { progress / 100f }, modifier = Modifier.weight(1f).height(Spacing.X1).clip(PillShape),
                                trackColor = AppTheme.extra.fill, drawStopIndicator = {})
                            Text(stringResource(R.string.properties_progress, progress), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                        }
                    } else {
                        val status = when (card.status) {
                            ContractStatus.CHECKOUT_WINDOW -> R.string.properties_checkout
                            ContractStatus.READY_TO_SIGN -> R.string.properties_sign_wait
                            ContractStatus.UNDER_REVIEW -> R.string.properties_review
                            else -> null
                        }
                        if (status != null) {
                            val checkout = card.status == ContractStatus.CHECKOUT_WINDOW
                            StatusChip(stringResource(status),
                                backgroundColor = if (checkout) AppTheme.extra.warningLight else MaterialTheme.colorScheme.primaryContainer,
                                textColor = if (checkout) AppTheme.extra.warning else MaterialTheme.colorScheme.primary)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun Attention(state: PropertiesUiState, onAction: (PropertiesAction) -> Unit) {
    if (state.alerts.isEmpty()) return
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Text(stringResource(R.string.properties_attention), style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.onBackground)
        if (state.catalog) {
            StatusChip(state.alerts.size.toString(), backgroundColor = MaterialTheme.colorScheme.error, textColor = MaterialTheme.colorScheme.onError)
        } else {
            Spacer(Modifier.weight(1f))
            TextButton(onClick = { onAction(PropertiesAction.ShowCatalog) }) { Text(stringResource(R.string.properties_all)) }
        }
    }
    state.alerts.forEach { alert ->
        val (title, detail, icon) = when (alert) {
            PropertyAlert.CHANGES -> Triple(R.string.properties_changes, if (state.catalog) R.string.properties_changes_detail else R.string.properties_living, Icons.Rounded.AutoAwesome)
            PropertyAlert.LEAK -> Triple(R.string.properties_leak, R.string.properties_leak_detail, Icons.Rounded.WaterDrop)
            PropertyAlert.URGENT -> Triple(R.string.properties_urgent, R.string.properties_urgent_detail, Icons.Rounded.Warning)
            PropertyAlert.SIGNATURE -> Triple(R.string.properties_act, R.string.properties_act_detail, Icons.Rounded.VerifiedUser)
            PropertyAlert.DISPUTES -> Triple(R.string.properties_disputes, R.string.properties_disputes_detail, Icons.Rounded.Warning)
            PropertyAlert.INSPECTION -> Triple(R.string.properties_inspection, R.string.properties_inspection_detail, Icons.Rounded.CameraAlt)
        }
        val (tint, background) = when (alert) {
            PropertyAlert.CHANGES -> AppTheme.extra.ai to AppTheme.extra.aiLight
            PropertyAlert.LEAK, PropertyAlert.URGENT -> MaterialTheme.colorScheme.error to AppTheme.extra.dangerLight
            PropertyAlert.DISPUTES -> AppTheme.extra.warning to AppTheme.extra.warningLight
            else -> MaterialTheme.colorScheme.primary to MaterialTheme.colorScheme.primaryContainer
        }
        ActionCardRow(stringResource(title), stringResource(detail), icon, tint, background, { onAction(PropertiesAction.Alert(alert)) },
            verticalPadding = if (state.catalog) Spacing.X3 else Spacing.X4)
    }
}

@Composable
private fun CatalogButton(text: String, icon: ImageVector, onClick: () -> Unit, modifier: Modifier = Modifier) {
    OutlinedButton(
        onClick = onClick,
        modifier = modifier.height(Dimens.ButtonHeight),
        contentPadding = PaddingValues(horizontal = Spacing.X2),
        shape = AppShapes.medium,
        border = BorderStroke(Spacing.X1 / 4, AppTheme.extra.line),
    ) {
        Icon(icon, null, Modifier.size(Spacing.X5), tint = MaterialTheme.colorScheme.onSurface)
        Spacer(Modifier.size(Spacing.X2))
        Text(text, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurface, textAlign = TextAlign.Center)
    }
}

@Composable
private fun EmptyProperties(onAction: (PropertiesAction) -> Unit) {
    Spacer(Modifier.height(Spacing.X2))
    Surface(shape = AppShapes.large, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Spacing.X4), horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            PhotoPlaceholder(Modifier.fillMaxWidth().aspectRatio(2.15f), shape = AppShapes.medium) {
                IconDisc(Icons.Rounded.Home, Dimens.ButtonHeightLarge, MaterialTheme.colorScheme.primaryContainer, MaterialTheme.colorScheme.primary)
            }
            Spacer(Modifier.height(Spacing.X1))
            Text(stringResource(R.string.properties_empty_title), style = MaterialTheme.typography.headlineMedium)
            Text(stringResource(R.string.properties_empty_description), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted, textAlign = TextAlign.Center)
        }
    }
    PrimaryButton(stringResource(R.string.properties_add), { onAction(PropertiesAction.Add) }, icon = Icons.Rounded.Add)
    SecondaryButton(stringResource(R.string.properties_code), { onAction(PropertiesAction.Invite) }, Modifier.fillMaxWidth(), icon = Icons.Rounded.PersonAdd)
    Spacer(Modifier.height(Spacing.X1))
    Text(stringResource(R.string.properties_how), style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.onBackground)
    Surface(shape = AppShapes.large, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(Spacing.X3), verticalArrangement = Arrangement.spacedBy(Spacing.X4)) {
            listOf(
                R.string.properties_step_photo to R.string.properties_step_photo_detail,
                R.string.properties_step_sign to R.string.properties_step_sign_detail,
                R.string.properties_step_ai to R.string.properties_step_ai_detail,
            ).forEachIndexed { index, (title, detail) ->
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X3)) {
                    Box(Modifier.size(Dimens.ChipHeight).background(MaterialTheme.colorScheme.primaryContainer, CircleShape),
                        contentAlignment = Alignment.Center) {
                        Text((index + 1).toString(), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                    }
                    Column {
                        Text(stringResource(title), style = MaterialTheme.typography.titleSmall)
                        Text(stringResource(detail), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                    }
                }
            }
        }
    }
}

@Composable
private fun BoxScope.CameraActionSheet(onAction: (PropertiesAction) -> Unit, sheetMaxHeight: Dp) {
    Box(Modifier.matchParentSize().background(MaterialTheme.colorScheme.scrim.copy(alpha = .52f))
        .clickable(onClickLabel = stringResource(R.string.properties_close_camera)) { onAction(PropertiesAction.CloseCamera) })
    Surface(
        modifier = Modifier.align(Alignment.BottomCenter).fillMaxWidth().heightIn(max = sheetMaxHeight),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(topStart = Spacing.X8, topEnd = Spacing.X8),
    ) {
        Column(
            Modifier.verticalScroll(rememberScrollState()).padding(horizontal = Dimens.ScreenPadding).padding(bottom = Spacing.X6),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(Spacing.X2),
        ) {
            Spacer(Modifier.padding(top = Spacing.X2).size(Dimens.ButtonHeight, Spacing.X1).background(AppTheme.extra.line, PillShape))
            Spacer(Modifier.height(Spacing.X1))
            Text(stringResource(R.string.properties_camera_title), style = MaterialTheme.typography.headlineMedium)
            Text(stringResource(R.string.properties_camera_subtitle), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted, textAlign = TextAlign.Center)
            Spacer(Modifier.height(Spacing.X2))
            ActionCardRow(stringResource(R.string.properties_camera_problem), stringResource(R.string.properties_camera_problem_detail), Icons.Rounded.WaterDrop,
                MaterialTheme.colorScheme.error, AppTheme.extra.dangerLight, { onAction(PropertiesAction.Capture(CameraTask.PROBLEM)) },
                background = MaterialTheme.colorScheme.background)
            ActionCardRow(stringResource(R.string.properties_camera_inventory), stringResource(R.string.properties_camera_inventory_detail), Icons.Rounded.CameraAlt,
                MaterialTheme.colorScheme.primary, MaterialTheme.colorScheme.primaryContainer, { onAction(PropertiesAction.Capture(CameraTask.INVENTORY)) },
                background = MaterialTheme.colorScheme.background)
            ActionCardRow(stringResource(R.string.properties_camera_inspection), stringResource(R.string.properties_camera_inspection_detail), Icons.Rounded.Visibility,
                AppTheme.extra.warning, AppTheme.extra.warningLight, { onAction(PropertiesAction.Capture(CameraTask.INSPECTION)) },
                background = MaterialTheme.colorScheme.background)
            Text(stringResource(R.string.properties_camera_note), Modifier.padding(Spacing.X2), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted, textAlign = TextAlign.Center)
        }
    }
}

@Preview(name = "02", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun PropertiesHomePreview() {
    FixsnapTheme { PropertiesScreen(PropertiesPreviewData.Home, {}) }
}

@Preview(name = "n02b", showBackground = true, widthDp = 390, heightDp = 1260)
@Composable
private fun PropertiesCatalogPreview() {
    FixsnapTheme { PropertiesScreen(PropertiesPreviewData.Catalog, {}) }
}

@Preview(name = "n15a", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun PropertiesEmptyPreview() {
    FixsnapTheme { PropertiesScreen(PropertiesPreviewData.Empty, {}) }
}

@Preview(name = "na1", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun PropertiesCameraPreview() {
    FixsnapTheme { PropertiesScreen(PropertiesPreviewData.Camera, {}) }
}

