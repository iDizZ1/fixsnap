package com.example.fixsnap.feature.acts

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.FilterAlt
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.ui.components.ActChip
import com.example.fixsnap.ui.components.ActStatusChip
import com.example.fixsnap.ui.components.AppBottomBar
import com.example.fixsnap.ui.components.BottomTab
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.InspectionChoice
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun ActsScreen(state: ActsUiState, onAction: (ActsAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    val allLabel = stringResource(R.string.acts_all, state.acts.size)
    val filters = listOf(null to allLabel) + state.properties.map { it to stringResource(it) }
    val visible = state.acts.filter { state.selectedProperty == null || it.property == state.selectedProperty }
    var menuOpen by remember { mutableStateOf(false) }

    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            Row(
                Modifier.fillMaxWidth().padding(start = Dimens.ScreenPadding, end = Dimens.ScreenPadding, top = Spacing.X6, bottom = Spacing.X2),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(stringResource(R.string.nav_acts), Modifier.weight(1f), style = MaterialTheme.typography.headlineLarge)
                Box {
                    Surface(onClick = { menuOpen = true }, shape = CircleShape, color = colors.surface) {
                        Box(Modifier.padding(Spacing.X3), contentAlignment = Alignment.Center) {
                            Icon(Icons.Outlined.FilterAlt, stringResource(R.string.acts_filter))
                        }
                    }
                    DropdownMenu(expanded = menuOpen, onDismissRequest = { menuOpen = false }) {
                        filters.forEach { (property, label) ->
                            DropdownMenuItem(text = { Text(label) }, onClick = {
                                onAction(ActsAction.SelectProperty(property))
                                menuOpen = false
                            })
                        }
                    }
                }
            }
            LazyRow(
                contentPadding = PaddingValues(horizontal = Dimens.ScreenPadding),
                horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
            ) {
                items(filters) { (property, label) ->
                    InspectionChoice(
                        label, property == state.selectedProperty, { onAction(ActsAction.SelectProperty(property)) },
                        outlined = false, height = Spacing.X8,
                    )
                }
            }
            LazyColumn(
                modifier = Modifier.weight(1f),
                contentPadding = PaddingValues(horizontal = Dimens.ScreenPadding, vertical = Spacing.X4),
                verticalArrangement = Arrangement.spacedBy(Spacing.X2 + Spacing.X1 / 2),
            ) {
                items(visible, key = { it.title }) { act ->
                    ActListCard(act) { onAction(ActsAction.Open(act)) }
                }
            }
            AppBottomBar(BottomTab.ACTS, { onAction(ActsAction.Tab(it)) }, { onAction(ActsAction.Camera) })
        }
    }
}

@Composable
private fun ActListCard(act: ActListEntry, onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Surface(onClick = onClick, shape = MaterialTheme.shapes.large, color = colors.surface) {
        Row(
            Modifier.fillMaxWidth().heightIn(min = Spacing.X8 * 3 + Spacing.X2)
                .padding(horizontal = Spacing.X3, vertical = Spacing.X4),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        ) {
            IconDisc(Icons.Outlined.Description, Spacing.X8 + Spacing.X1, colors.background, colors.onSurface)
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                Column {
                    Text(stringResource(act.title), style = MaterialTheme.typography.titleMedium)
                    Text(stringResource(act.detail), style = AppText.Text13, color = AppTheme.extra.muted)
                }
                FlowRow(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(Spacing.X1),
                    verticalArrangement = Arrangement.spacedBy(Spacing.X1),
                    itemVerticalAlignment = Alignment.CenterVertically,
                ) {
                    ActStatusChip(act.status, if (act.needsYourSignature) stringResource(R.string.acts_your_signature) else null)
                    ActChip(
                        stringResource(if (act.role == Role.OWNER) R.string.properties_owner else R.string.properties_tenant),
                        style = StatusChipStyle.NEUTRAL,
                    )
                    Text(
                        act.date ?: stringResource(R.string.compare_amount_none),
                        Modifier.weight(1f, fill = true),
                        style = MaterialTheme.typography.bodySmall,
                        color = AppTheme.extra.muted,
                        textAlign = androidx.compose.ui.text.style.TextAlign.End,
                    )
                }
            }
        }
    }
}

@Preview(name = "na2", widthDp = 390, heightDp = 784, showBackground = true)
@Composable
private fun ActsHomePreview() {
    FixsnapTheme { ActsScreen(ActsPreviewData.Home, {}) }
}
