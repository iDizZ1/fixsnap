package com.example.fixsnap.feature.camera

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material.icons.rounded.FlashOff
import androidx.compose.material.icons.rounded.FlashOn
import androidx.compose.material.icons.rounded.LightMode
import androidx.compose.material.icons.rounded.Sync
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material.icons.rounded.Visibility
import androidx.compose.material.icons.rounded.VisibilityOff
import androidx.compose.material.icons.rounded.WifiOff
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.EvidenceActionRow
import com.example.fixsnap.ui.components.EvidenceSheet
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing
import kotlin.math.roundToInt

@Composable
fun CameraScreen(state: CameraUiState, onAction: (CameraAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Surface(modifier.fillMaxSize(), color = colors.onSurface, contentColor = colors.onPrimary) {
        Column {
            CameraHeader(state, onAction)
            Box(Modifier.weight(1f).fillMaxWidth()) {
                CameraViewport(state.scene)
            }
            when (val scene = state.scene) {
                is CameraScene.Capture -> CameraControls(onAction, count = scene.photoCount)
                is CameraScene.QualityCheck -> QualityActions(onAction)
                is CameraScene.Suggestion -> Box(Modifier.fillMaxWidth().fillMaxHeight(0.58f)) {
                    Box(Modifier.fillMaxWidth().height(Spacing.X8).background(colors.surfaceVariant))
                    SuggestionSheet(state.subject, scene, onAction, Modifier.matchParentSize())
                }
                is CameraScene.Inspection -> CameraControls(onAction, inspection = scene)
            }
        }
    }
}

@Composable
private fun CameraHeader(state: CameraUiState, onAction: (CameraAction) -> Unit) {
    val canAdjustFlash = state.scene is CameraScene.Capture || state.scene is CameraScene.Inspection
    Row(
        modifier = Modifier.fillMaxWidth().defaultMinSize(minHeight = Dimens.ButtonHeightLarge)
            .padding(horizontal = Spacing.X2, vertical = Spacing.X1),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (state.scene is CameraScene.QualityCheck) {
            Spacer(Modifier.size(Dimens.ButtonHeight))
        } else {
            IconButton(onClick = { onAction(CameraAction.Close) }) {
                Icon(Icons.Rounded.Close, stringResource(R.string.camera_close), modifier = Modifier.size(Spacing.X6))
            }
        }
        Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(
                stringResource(R.string.camera_context, stringResource(state.room), stringResource(state.subject)),
                style = MaterialTheme.typography.titleMedium,
                textAlign = TextAlign.Center,
            )
            Text(
                stringResource(state.progressLabel, state.position, state.total),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onPrimary.copy(alpha = 0.64f),
                textAlign = TextAlign.Center,
            )
        }
        if (canAdjustFlash) {
            IconButton(onClick = { onAction(CameraAction.ToggleFlash) }) {
                Icon(
                    if (state.flashEnabled) Icons.Rounded.FlashOn else Icons.Rounded.FlashOff,
                    stringResource(R.string.camera_flash),
                    modifier = Modifier.size(Spacing.X6),
                )
            }
        } else {
            Spacer(Modifier.size(Dimens.ButtonHeight))
        }
    }
}

@Composable
private fun BoxScope.CameraViewport(scene: CameraScene) {
    val colors = MaterialTheme.colorScheme
    PhotoPlaceholder(Modifier.matchParentSize(), shape = RectangleShape, backgroundColor = colors.surfaceVariant)
    when (scene) {
        is CameraScene.Capture -> {
            CameraGrid(Modifier.matchParentSize())
            DetectionFrame(scene.detection, Modifier.align(Alignment.Center))
            CameraTimestamp(scene.evidence, Modifier.align(Alignment.BottomStart).padding(Spacing.X4))
        }
        is CameraScene.QualityCheck -> {
            Box(Modifier.matchParentSize().background(colors.onSurface.copy(alpha = 0.65f)))
            QualityMessage(scene, Modifier.align(Alignment.Center).padding(horizontal = Spacing.X6))
        }
        is CameraScene.Suggestion -> {
            if (scene.savedOffline) {
                CameraTag(
                    text = stringResource(R.string.camera_saved_offline),
                    modifier = Modifier.align(Alignment.TopStart).padding(Spacing.X4),
                    icon = Icons.Rounded.WifiOff,
                )
            }
            DetectionFrame(
                scene.detection,
                modifier = Modifier.align(Alignment.BottomCenter).padding(bottom = Spacing.X5),
                compact = true,
            )
        }
        is CameraScene.Inspection -> {
            if (scene.referenceVisible) {
                PhotoPlaceholder(
                    Modifier.matchParentSize().alpha(scene.opacity).padding(start = Spacing.X4, top = Spacing.X4),
                    shape = RectangleShape,
                    backgroundColor = colors.primaryContainer,
                    iconColor = colors.primary,
                )
            }
            CameraGrid(Modifier.matchParentSize())
            Column(
                Modifier.align(Alignment.TopStart).fillMaxWidth().padding(Spacing.X4),
                verticalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                CameraTag(
                    stringResource(R.string.camera_alignment, scene.match),
                    Modifier.align(Alignment.CenterHorizontally),
                    dot = true,
                )
                if (scene.referenceVisible) {
                    StatusChip(stringResource(R.string.camera_before_dated, scene.referenceDate),
                        backgroundColor = colors.surface, textColor = colors.onSurface)
                }
            }
            CameraTimestamp(scene.evidence, Modifier.align(Alignment.BottomStart).padding(Spacing.X4))
        }
    }
}

@Composable
private fun CameraGrid(modifier: Modifier = Modifier) {
    val line = MaterialTheme.colorScheme.onPrimary.copy(alpha = 0.66f)
    Canvas(modifier) {
        val stroke = (Spacing.X1 / 4).toPx()
        for (fraction in listOf(1f / 3f, 2f / 3f)) {
            val x = size.width * fraction
            val y = size.height * fraction
            drawLine(line, Offset(x, 0f), Offset(x, size.height), strokeWidth = stroke)
            drawLine(line, Offset(0f, y), Offset(size.width, y), strokeWidth = stroke)
        }
    }
}

@Composable
private fun DetectionFrame(detection: CameraDetection, modifier: Modifier, compact: Boolean = false) {
    val detect = AppTheme.extra.detect
    Column(modifier.fillMaxWidth().padding(horizontal = Spacing.X4)) {
        StatusChip(
            text = stringResource(R.string.camera_detection, stringResource(detection.label), detection.confidence),
            modifier = if (compact) Modifier.align(Alignment.CenterHorizontally) else Modifier,
            icon = if (compact) null else Icons.Rounded.AutoAwesome,
            backgroundColor = detect,
            textColor = MaterialTheme.colorScheme.onSurface,
        )
        Spacer(Modifier.height(Spacing.X1))
        Box(
            Modifier.align(Alignment.CenterHorizontally)
                .fillMaxWidth(if (compact) 0.38f else 1f)
                .height(if (compact) Spacing.X8 * 2 else Spacing.X8 * 4 + Spacing.X3)
                .border(Spacing.X1 / 2, detect, MaterialTheme.shapes.medium),
        )
    }
}

@Composable
private fun CameraTimestamp(evidence: CameraEvidence, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Column(
        modifier.widthIn(min = Spacing.X8 * 8 + Spacing.X4).clip(MaterialTheme.shapes.small)
            .background(colors.onSurface.copy(alpha = 0.7f))
            .padding(horizontal = Spacing.X3, vertical = Spacing.X2),
        verticalArrangement = Arrangement.spacedBy(Spacing.X1),
    ) {
        Text(evidence.timestamp, style = MaterialTheme.typography.titleSmall, color = colors.onPrimary)
        Text(evidence.location, style = MaterialTheme.typography.bodySmall, color = colors.onPrimary.copy(alpha = 0.82f))
        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X1), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Rounded.VerifiedUser, null, Modifier.size(Spacing.X3), tint = AppTheme.extra.detect)
            Text(stringResource(R.string.camera_hash, evidence.hash), style = MaterialTheme.typography.labelMedium, color = AppTheme.extra.detect)
        }
    }
}

@Composable
private fun CameraTag(text: String, modifier: Modifier = Modifier, icon: ImageVector? = null, dot: Boolean = false) {
    val colors = MaterialTheme.colorScheme
    Row(
        modifier.clip(PillShape).background(colors.onSurface.copy(alpha = 0.72f))
            .padding(horizontal = Spacing.X3, vertical = Spacing.X2),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (icon != null) Icon(icon, null, Modifier.size(Spacing.X3), tint = colors.onPrimary)
        if (dot) Box(Modifier.size(Spacing.X3).background(AppTheme.extra.detect, CircleShape))
        Text(
            text,
            style = if (icon == null) AppText.Text13Strong else MaterialTheme.typography.labelSmall,
            color = colors.onPrimary,
            textAlign = TextAlign.Center,
        )
    }
}

@Composable
private fun CameraControls(
    onAction: (CameraAction) -> Unit,
    count: Int? = null,
    inspection: CameraScene.Inspection? = null,
) {
    val colors = MaterialTheme.colorScheme
    Column(
        modifier = Modifier.fillMaxWidth().padding(horizontal = Spacing.X4)
            .padding(top = Spacing.X2, bottom = Spacing.X8 + Spacing.X2),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(Spacing.X2),
    ) {
        if (inspection != null) ReferenceSlider(inspection, onAction)
        Text(
            stringResource(if (inspection == null) R.string.camera_capture_hint else R.string.camera_align_hint),
            modifier = Modifier.clip(PillShape).background(colors.onPrimary.copy(alpha = 0.12f))
                .padding(horizontal = Spacing.X3, vertical = Spacing.X2),
            style = AppText.Text13,
            textAlign = TextAlign.Center,
        )
        Text(stringResource(R.string.camera_photo), style = AppText.Overline, color = AppTheme.extra.warningLight)
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceAround,
            verticalAlignment = Alignment.Top,
        ) {
            LastPhoto(count, onClick = { onAction(CameraAction.OpenLastPhoto) })
            CameraShutter { onAction(CameraAction.TakePhoto) }
            Column(
                modifier = Modifier.widthIn(min = Dimens.ButtonHeight),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                IconButton(
                    onClick = { onAction(if (inspection == null) CameraAction.SwitchLens else CameraAction.ToggleReference) },
                    modifier = Modifier.padding(top = Spacing.X4)
                        .background(colors.onPrimary.copy(alpha = 0.13f), CircleShape),
                ) {
                    val icon = when {
                        inspection == null -> Icons.Rounded.Sync
                        inspection.referenceVisible -> Icons.Rounded.Visibility
                        else -> Icons.Rounded.VisibilityOff
                    }
                    val description = when {
                        inspection == null -> R.string.camera_switch_lens
                        inspection.referenceVisible -> R.string.camera_hide_before
                        else -> R.string.camera_show_before
                    }
                    Icon(icon, stringResource(description))
                }
                if (inspection != null) {
                    Text(
                        stringResource(if (inspection.referenceVisible) R.string.camera_hide_before else R.string.camera_show_before),
                        Modifier.padding(top = Spacing.X1),
                        style = MaterialTheme.typography.labelSmall,
                        color = colors.onPrimary.copy(alpha = 0.7f),
                    )
                }
            }
        }
    }
}

@Composable
private fun LastPhoto(count: Int?, onClick: () -> Unit) {
    val label = stringResource(R.string.camera_open_last_photo)
    Box(Modifier.padding(top = Spacing.X4)) {
        PhotoPlaceholder(
            Modifier.size(Dimens.ButtonHeightLarge).clip(MaterialTheme.shapes.medium)
                .border(Spacing.X1 / 2, MaterialTheme.colorScheme.onPrimary, MaterialTheme.shapes.medium)
                .clickable(role = Role.Button, onClick = onClick).semantics { contentDescription = label },
            shape = MaterialTheme.shapes.medium,
        )
        if (count != null) {
            Text(
                count.toString(),
                Modifier.align(Alignment.TopEnd).background(MaterialTheme.colorScheme.primary, CircleShape)
                    .padding(horizontal = Spacing.X2, vertical = Spacing.X1),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onPrimary,
            )
        }
    }
}

@Composable
private fun CameraShutter(onClick: () -> Unit) {
    val label = stringResource(R.string.camera_shutter)
    val light = MaterialTheme.colorScheme.onPrimary
    Box(
        Modifier.size(Spacing.X8 * 2 + Spacing.X5).clip(CircleShape).border(Spacing.X1, light, CircleShape)
            .clickable(role = Role.Button, onClick = onClick).semantics { contentDescription = label }
            .padding(Spacing.X2),
    ) {
        Box(Modifier.fillMaxSize().background(light, CircleShape))
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ReferenceSlider(inspection: CameraScene.Inspection, onAction: (CameraAction) -> Unit) {
    val colors = MaterialTheme.colorScheme
    val label = stringResource(R.string.camera_before)
    Row(
        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(label, style = MaterialTheme.typography.bodySmall, color = colors.onPrimary.copy(alpha = 0.7f))
        Slider(
            value = inspection.opacity,
            onValueChange = { onAction(CameraAction.ChangeOpacity(it)) },
            modifier = Modifier.weight(1f).semantics { contentDescription = label },
            enabled = inspection.referenceVisible,
            thumb = {
                Box(Modifier.size(Spacing.X5).background(colors.onPrimary, CircleShape))
            },
            track = {
                Box(Modifier.fillMaxWidth().height(Spacing.X1).background(colors.onPrimary.copy(alpha = 0.28f), PillShape)) {
                    Box(
                        Modifier.fillMaxHeight().fillMaxWidth(inspection.opacity)
                            .background(colors.onPrimary.copy(alpha = if (inspection.referenceVisible) 1f else 0.48f), PillShape),
                    )
                }
            },
        )
        Text(stringResource(R.string.camera_percentage, (inspection.opacity * 100).roundToInt()), style = MaterialTheme.typography.labelMedium)
    }
}

@Composable
private fun QualityMessage(scene: CameraScene.QualityCheck, modifier: Modifier = Modifier) {
    Surface(modifier.fillMaxWidth(), shape = MaterialTheme.shapes.large, color = MaterialTheme.colorScheme.surface) {
        Column(
            modifier = Modifier.padding(horizontal = Spacing.X4, vertical = Spacing.X5),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(Spacing.X3),
        ) {
            IconDisc(Icons.Rounded.LightMode, Dimens.ButtonHeightLarge, AppTheme.extra.warningLight, AppTheme.extra.warning)
            Text(stringResource(R.string.camera_low_light), style = MaterialTheme.typography.headlineMedium, textAlign = TextAlign.Center)
            Text(
                stringResource(R.string.camera_low_light_hint),
                style = MaterialTheme.typography.bodyMedium,
                color = AppTheme.extra.muted,
                textAlign = TextAlign.Center,
            )
            StatusChip(
                stringResource(R.string.camera_brightness, scene.brightness, scene.minimumBrightness),
                Modifier.padding(top = Spacing.X2),
                style = StatusChipStyle.WORN,
            )
        }
    }
}

@Composable
private fun QualityActions(onAction: (CameraAction) -> Unit) {
    Column(
        Modifier.fillMaxWidth().heightIn(min = Spacing.X8 * 7)
            .padding(horizontal = Dimens.ScreenPadding, vertical = Spacing.X4),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.SpaceBetween,
    ) {
        Text(
            stringResource(R.string.camera_other_checks),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onPrimary.copy(alpha = 0.65f),
            textAlign = TextAlign.Center,
        )
        PrimaryButton(
            text = stringResource(R.string.camera_retake),
            onClick = { onAction(CameraAction.Retake) },
            modifier = Modifier.padding(top = Spacing.X4),
            icon = Icons.Rounded.CameraAlt,
        )
        TextButton(onClick = { onAction(CameraAction.KeepPhoto) }) {
            Text(stringResource(R.string.camera_keep_photo), style = MaterialTheme.typography.labelLarge)
        }
    }
}

@Composable
private fun SuggestionSheet(
    subject: Int,
    scene: CameraScene.Suggestion,
    onAction: (CameraAction) -> Unit,
    modifier: Modifier = Modifier,
) {
    val title = stringResource(R.string.camera_ai_suggests)
    val ai = AppTheme.extra.ai
    EvidenceSheet(title, modifier) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
        ) {
            IconDisc(Icons.Rounded.AutoAwesome, Spacing.X8, ai, MaterialTheme.colorScheme.onPrimary)
            Text(title, Modifier.weight(1f), style = MaterialTheme.typography.titleLarge)
            Text(stringResource(R.string.camera_draft), style = MaterialTheme.typography.labelMedium, color = ai)
        }
        Spacer(Modifier.height(Spacing.X3))
        SuggestionField(stringResource(R.string.camera_name)) { Text(stringResource(subject), style = MaterialTheme.typography.titleSmall) }
        SuggestionField(stringResource(R.string.camera_category)) { Text(stringResource(scene.category), style = MaterialTheme.typography.titleSmall) }
        SuggestionField(stringResource(R.string.item_condition)) { StatusChip(stringResource(scene.condition), style = StatusChipStyle.WORN) }
        SuggestionField(stringResource(R.string.camera_defect)) { Text(stringResource(scene.defect), style = MaterialTheme.typography.titleSmall) }
        EvidenceActionRow(
            stringResource(R.string.camera_edit), stringResource(R.string.camera_accept),
            onSecondary = { onAction(CameraAction.EditSuggestion) },
            onPrimary = { onAction(CameraAction.AcceptSuggestion) },
            modifier = Modifier.padding(top = Spacing.X3),
            secondaryIcon = Icons.Rounded.Edit,
            primaryIcon = Icons.Rounded.Check,
            primaryColor = ai,
        )
        Row(Modifier.fillMaxWidth().padding(top = Spacing.X2), horizontalArrangement = Arrangement.SpaceBetween) {
            TextButton(onClick = { onAction(CameraAction.FinishRoom) }) {
                Text(stringResource(R.string.camera_finish_room), color = MaterialTheme.colorScheme.onSurface, style = MaterialTheme.typography.titleSmall)
            }
            TextButton(onClick = { onAction(CameraAction.NextItem) }) {
                Text(stringResource(R.string.camera_next_item), style = MaterialTheme.typography.titleSmall)
            }
        }
    }
}

@Composable
private fun SuggestionField(label: String, value: @Composable () -> Unit) {
    Row(
        Modifier.fillMaxWidth().heightIn(min = Spacing.X8 + Spacing.X2).padding(horizontal = Spacing.X2),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
    ) {
        Text(label, Modifier.weight(0.34f), style = AppText.Text13, color = AppTheme.extra.muted)
        Box(Modifier.weight(0.66f)) { value() }
        Icon(Icons.Rounded.AutoAwesome, null, Modifier.size(Spacing.X3), tint = AppTheme.extra.ai)
    }
    HorizontalDivider(Modifier.padding(horizontal = Spacing.X2), color = AppTheme.extra.fill)
}

@Preview(name = "05 · Фотофиксация", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun CapturePreview() {
    FixsnapTheme { CameraScreen(CameraPreviewData.Capture, {}) }
}

@Preview(name = "n05b · Проверка качества", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun QualityCheckPreview() {
    FixsnapTheme { CameraScreen(CameraPreviewData.QualityCheck, {}) }
}

@Preview(name = "n05c · Предложение AI", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun SuggestionPreview() {
    FixsnapTheme { CameraScreen(CameraPreviewData.Suggestion, {}) }
}

@Preview(name = "n14c · Осмотр", widthDp = 390, heightDp = 800, showBackground = true)
@Composable
private fun InspectionCameraPreview() {
    FixsnapTheme { CameraScreen(CameraPreviewData.Inspection, {}) }
}
