package com.example.fixsnap.feature.property

import androidx.annotation.StringRes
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
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.DeleteOutline
import androidx.compose.material.icons.rounded.Description
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.semantics.semantics
import com.example.fixsnap.R
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
internal fun OwnerMenuSheet(
    @StringRes address: Int,
    canDelete: Boolean,
    onDismiss: () -> Unit,
    onSelect: (OwnerMenuOption) -> Unit,
    modifier: Modifier = Modifier,
) {
    val close = stringResource(R.string.property_menu_close)
    val title = stringResource(R.string.property_owner_actions)
    Box(modifier.fillMaxSize(), contentAlignment = Alignment.BottomCenter) {
        Box(
            Modifier.matchParentSize()
                .background(MaterialTheme.colorScheme.onSurface.copy(alpha = 0.54f))
                .semantics { contentDescription = close }
                .clickable(onClick = onDismiss),
        )
        Surface(
            modifier = Modifier.fillMaxWidth().semantics { paneTitle = title },
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(topStart = Spacing.X8, topEnd = Spacing.X8),
        ) {
            Column(
                modifier = Modifier.verticalScroll(rememberScrollState())
                    .padding(horizontal = Spacing.X8)
                    .padding(top = Spacing.X2, bottom = Spacing.X8),
            ) {
                Spacer(
                    Modifier.align(Alignment.CenterHorizontally)
                        .width(Spacing.X6 * 2).height(Spacing.X1)
                        .clip(PillShape).background(AppTheme.extra.line),
                )
                Spacer(Modifier.height(Spacing.X5))
                Text(stringResource(address), style = MaterialTheme.typography.titleLarge)
                Text(title, style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
                Spacer(Modifier.height(Spacing.X3))
                OwnerMenuRow(Icons.Rounded.Edit, R.string.property_edit, onClick = { onSelect(OwnerMenuOption.EDIT) })
                OwnerMenuRow(
                    Icons.Rounded.CameraAlt, R.string.property_request_inspection,
                    detail = R.string.property_request_inspection_detail,
                    onClick = { onSelect(OwnerMenuOption.REQUEST_INSPECTION) },
                )
                OwnerMenuRow(
                    Icons.Rounded.Description, R.string.property_new_contract,
                    detail = R.string.property_new_contract_detail,
                    onClick = { onSelect(OwnerMenuOption.NEW_CONTRACT) },
                )
                OwnerMenuRow(
                    Icons.Rounded.DeleteOutline, R.string.property_delete_draft,
                    detail = if (canDelete) null else R.string.property_delete_draft_detail,
                    enabled = canDelete,
                    onClick = { onSelect(OwnerMenuOption.DELETE_DRAFT) },
                )
            }
        }
    }
}

@Composable
private fun OwnerMenuRow(
    icon: ImageVector,
    @StringRes label: Int,
    onClick: () -> Unit,
    @StringRes detail: Int? = null,
    enabled: Boolean = true,
) {
    val color = if (enabled) MaterialTheme.colorScheme.onSurface else AppTheme.extra.subtle
    Row(
        modifier = Modifier.fillMaxWidth().heightIn(min = Spacing.X8 + Spacing.X6)
            .clickable(enabled = enabled, onClick = onClick)
            .padding(vertical = Spacing.X2),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X4),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(Spacing.X5))
        Column {
            Text(stringResource(label), style = MaterialTheme.typography.labelLarge, color = color)
            if (detail != null) {
                Text(stringResource(detail), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
            }
        }
    }
    HorizontalDivider(Modifier.padding(start = Spacing.X6 + Spacing.X3), color = AppTheme.extra.fill)
}
