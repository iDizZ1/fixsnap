package com.example.fixsnap.feature.item

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.Send
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.hideFromAccessibility
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ItemCondition
import com.example.fixsnap.ui.components.EvidenceSheet
import com.example.fixsnap.ui.components.EvidenceThumbnail
import com.example.fixsnap.ui.components.ItemConditionPicker
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.inventoryDashedBorder
import com.example.fixsnap.ui.components.labelResource
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun DisputeScreen(state: DisputeUiState, onAction: (DisputeAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    val title = stringResource(R.string.dispute_title)
    val dismiss = stringResource(R.string.dialog_cancel)
    BackHandler { onAction(DisputeAction.Dismiss) }
    Box(modifier.fillMaxSize()) {
        ItemScreen(state.item, onAction = {}, modifier = Modifier.semantics { hideFromAccessibility() })
        Box(
            Modifier.matchParentSize().background(colors.onSurface.copy(alpha = 0.54f))
                .clickable(role = Role.Button) { onAction(DisputeAction.Dismiss) }
                .semantics { contentDescription = dismiss },
        )
        EvidenceSheet(
            title = title,
            modifier = Modifier.align(Alignment.BottomCenter).imePadding().fillMaxHeight(0.74f),
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(Spacing.X4)) {
                Column(verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                    Text(title, style = MaterialTheme.typography.headlineMedium)
                    Text(
                        stringResource(
                            R.string.dispute_item_current,
                            stringResource(state.item.name),
                            stringResource(state.item.condition.labelResource()),
                        ),
                        style = MaterialTheme.typography.bodyMedium,
                        color = AppTheme.extra.muted,
                    )
                }
                DisputePhotos(state.photos, state.maxPhotos) { onAction(DisputeAction.AddPhoto) }
                Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                    Text(stringResource(R.string.dispute_correct_condition), style = MaterialTheme.typography.titleMedium)
                    ItemConditionPicker(
                        selected = state.suggestedCondition,
                        options = listOf(ItemCondition.WORN, ItemCondition.DAMAGED, ItemCondition.NOT_WORKING),
                        onSelect = { onAction(DisputeAction.SelectCondition(it)) },
                    )
                }
                Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                    val label = stringResource(R.string.item_comment)
                    Text(label, style = MaterialTheme.typography.titleMedium)
                    OutlinedTextField(
                        value = state.comment,
                        onValueChange = { onAction(DisputeAction.EditComment(it)) },
                        modifier = Modifier.fillMaxWidth().heightIn(min = Spacing.X8 * 2)
                            .semantics { contentDescription = label },
                        minLines = 2,
                        colors = OutlinedTextFieldDefaults.colors(unfocusedBorderColor = colors.primary),
                        shape = MaterialTheme.shapes.medium,
                        textStyle = MaterialTheme.typography.bodyMedium,
                    )
                }
                PrimaryButton(
                    stringResource(R.string.dispute_send),
                    onClick = { onAction(DisputeAction.Send) },
                    enabled = state.canSend,
                    height = Dimens.ButtonHeightLarge,
                    icon = Icons.AutoMirrored.Rounded.Send,
                )
                Text(
                    stringResource(R.string.dispute_status_note, stringResource(R.string.room_review_disputed)),
                    modifier = Modifier.fillMaxWidth(),
                    style = MaterialTheme.typography.bodySmall,
                    color = AppTheme.extra.muted,
                    textAlign = TextAlign.Center,
                )
            }
        }
    }
}

@Composable
private fun DisputePhotos(photos: List<String>, maxPhotos: Int, onAdd: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(stringResource(R.string.dispute_photo_required), style = MaterialTheme.typography.titleMedium)
            Text(
                stringResource(R.string.dispute_photo_progress, photos.size, maxPhotos),
                color = AppTheme.extra.muted, style = MaterialTheme.typography.bodyMedium,
            )
        }
        Row(
            Modifier.horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
        ) {
            val thumbnail = Modifier.size(width = Spacing.X8 * 3, height = Spacing.X8 * 2 + Spacing.X4)
            photos.forEach { timestamp -> EvidenceThumbnail(thumbnail, timestamp) }
            if (photos.size < maxPhotos) {
                Column(
                    modifier = thumbnail.clip(MaterialTheme.shapes.small).background(colors.background)
                        .inventoryDashedBorder(Spacing.X3).clickable(role = Role.Button, onClick = onAdd),
                    verticalArrangement = Arrangement.spacedBy(Spacing.X2, Alignment.CenterVertically),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Icon(Icons.Rounded.CameraAlt, null, tint = colors.primary, modifier = Modifier.size(Spacing.X5))
                    Text(stringResource(R.string.dispute_more_photo), style = MaterialTheme.typography.labelMedium, color = colors.primary)
                }
            }
        }
    }
}

@Preview(name = "n06c · Оспорить пункт", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun DisputeFormPreview() {
    FixsnapTheme { DisputeScreen(DisputePreviewData.form(), {}) }
}
