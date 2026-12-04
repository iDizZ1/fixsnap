package com.example.fixsnap.feature.requests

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
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.MoreHoriz
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.feature.property.PropertyTab
import com.example.fixsnap.ui.components.InspectionCard
import com.example.fixsnap.ui.components.InspectionChoice
import com.example.fixsnap.ui.components.InventoryFooter
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.RequestStatusBadge
import com.example.fixsnap.ui.components.SectionToolbar
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun RequestsListScreen(state: RequestsListUiState, onAction: (RequestsListAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    val openCount = state.entries.count { !it.closed }
    val visible = state.entries.filter { it.closed == (state.filter == RequestFilter.CLOSED) }
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            SectionToolbar(
                stringResource(R.string.property_requests), { onAction(RequestsListAction.Back) },
                stringResource(state.address),
            ) {
                IconButton(onClick = { onAction(RequestsListAction.More) }) {
                    Icon(Icons.Rounded.MoreHoriz, stringResource(R.string.profile_more))
                }
            }
            Column(
                Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding).padding(vertical = Spacing.X2),
                verticalArrangement = Arrangement.spacedBy(Spacing.X4),
            ) {
                RequestPropertyTabs(state.actCount, openCount) { onAction(RequestsListAction.SelectTab(it)) }
                Row(Modifier.selectableGroup(), horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                    val labels = listOf(
                        RequestFilter.OPEN to stringResource(R.string.requests_open, openCount),
                        RequestFilter.CLOSED to stringResource(R.string.requests_closed, state.entries.size - openCount),
                    )
                    labels.forEach { (filter, label) ->
                        InspectionChoice(
                            label, filter == state.filter, { onAction(RequestsListAction.SelectFilter(filter)) },
                            outlined = false, height = Spacing.X8,
                        )
                    }
                }
                Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2 + Spacing.X1 / 2)) {
                    visible.forEach { entry -> RequestCard(entry) { sample -> onAction(RequestsListAction.Open(sample)) } }
                }
                InspectionCard(color = colors.primaryContainer) {
                    Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X3), verticalAlignment = Alignment.Top) {
                        Icon(Icons.Outlined.Lock, null, Modifier.size(Spacing.X5), tint = colors.primary)
                        Text(stringResource(R.string.requests_close_hint), style = MaterialTheme.typography.bodyMedium)
                    }
                }
            }
            InventoryFooter(hint = null) {
                PrimaryButton(
                    stringResource(R.string.item_report_problem), { onAction(RequestsListAction.ReportProblem) },
                    containerColor = colors.onSurface, contentColor = colors.onPrimary, icon = Icons.Rounded.Add,
                )
            }
        }
    }
}

@Composable
private fun RequestPropertyTabs(actCount: Int, openCount: Int, onSelect: (PropertyTab) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val labels = listOf(
        PropertyTab.INVENTORY to stringResource(R.string.property_inventory),
        PropertyTab.ACTS to stringResource(R.string.property_tab_count, stringResource(R.string.nav_acts), actCount),
        PropertyTab.REQUESTS to stringResource(R.string.property_tab_count, stringResource(R.string.property_requests), openCount),
        PropertyTab.HISTORY to stringResource(R.string.property_history),
    )
    Surface(color = colors.outlineVariant, shape = MaterialTheme.shapes.small) {
        Row(Modifier.fillMaxWidth().selectableGroup().padding(Spacing.X1), horizontalArrangement = Arrangement.spacedBy(Spacing.X1)) {
            labels.forEach { (tab, label) ->
                val selected = tab == PropertyTab.REQUESTS
                Box(
                    Modifier.weight(1f)
                        .background(if (selected) colors.surface else colors.outlineVariant, MaterialTheme.shapes.extraSmall)
                        .selectable(selected, role = Role.Tab, onClick = { onSelect(tab) })
                        .padding(horizontal = Spacing.X1, vertical = Spacing.X2),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        label,
                        style = MaterialTheme.typography.titleSmall,
                        color = if (selected) colors.onSurface else AppTheme.extra.muted,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
        }
    }
}

@Composable
private fun RequestCard(entry: RequestSummary, onOpen: (RequestSample) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val sample = entry.sample
    Surface(onClick = { if (sample != null) onOpen(sample) }, enabled = sample != null, shape = MaterialTheme.shapes.large, color = colors.surface) {
        Column(Modifier.fillMaxWidth().padding(Spacing.X3), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X3), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(Spacing.X8 * 2 + Spacing.X2)) { PhotoPlaceholder(Modifier.matchParentSize()) }
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.Top) {
                        Text(stringResource(entry.title), Modifier.weight(1f), style = MaterialTheme.typography.titleMedium)
                        Text(entry.time, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                    }
                    Text(stringResource(entry.location), style = AppText.Text13, color = AppTheme.extra.muted)
                    RequestStatusBadge(entry.status, entry.urgent)
                }
            }
            HorizontalDivider(color = colors.surfaceVariant)
            val tint = if (entry.aiNote) AppTheme.extra.ai else AppTheme.extra.muted
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                Icon(if (entry.aiNote) Icons.Rounded.AutoAwesome else Icons.Rounded.Build, null, Modifier.size(Spacing.X4), tint = tint)
                Text(stringResource(entry.note), style = AppText.Text13, color = tint)
            }
        }
    }
}

@Preview(name = "n10a", showBackground = true, widthDp = 390, heightDp = 784)
@Composable
private fun RequestsListPreview() {
    FixsnapTheme { RequestsListScreen(RequestsListPreviewData.Open, {}) }
}

@Preview(name = "Закрытые заявки", showBackground = true, widthDp = 390, heightDp = 784)
@Composable
private fun ClosedRequestsPreview() {
    FixsnapTheme { RequestsListScreen(RequestsListPreviewData.Closed, {}) }
}
