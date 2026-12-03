package com.example.fixsnap.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.rounded.Send
import androidx.compose.material.icons.rounded.AccessTime
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import com.example.fixsnap.R
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.ButtonShape
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
internal fun AssistantConversation(
    context: String?,
    onBack: () -> Unit,
    onHistory: () -> Unit,
    modifier: Modifier = Modifier,
    footer: @Composable () -> Unit = {},
    afterContent: @Composable () -> Unit = {},
    content: @Composable ColumnScope.() -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            AssistantHeader(stringResource(R.string.assistant_title), onBack, onHistory = onHistory)
            Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())) {
                Column(
                    modifier = Modifier.fillMaxWidth().padding(horizontal = Dimens.ScreenPadding)
                        .padding(top = Spacing.X2, bottom = Spacing.X4),
                    verticalArrangement = Arrangement.spacedBy(Spacing.X3),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    if (context != null) {
                        Text(
                            context,
                            modifier = Modifier.clip(PillShape).background(colors.surface)
                                .padding(horizontal = Spacing.X3, vertical = Spacing.X1 + Spacing.X1 / 2),
                            color = AppTheme.extra.muted,
                            style = MaterialTheme.typography.labelMedium,
                            textAlign = TextAlign.Center,
                        )
                    }
                    content()
                }
                afterContent()
            }
            footer()
        }
    }
}

@Composable
internal fun AssistantHeader(
    title: String,
    onBack: () -> Unit,
    modifier: Modifier = Modifier,
    onHistory: (() -> Unit)? = null,
) {
    Row(
        modifier = modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconButton(onClick = onBack) {
            Icon(Icons.AutoMirrored.Rounded.KeyboardArrowLeft, stringResource(R.string.onboarding_back))
        }
        Row(
            modifier = Modifier.weight(1f),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X2, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (onHistory != null) AssistantMark()
            Text(title, style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
        }
        if (onHistory != null) {
            IconButton(onClick = onHistory) {
                Icon(Icons.Rounded.AccessTime, stringResource(R.string.assistant_history))
            }
        } else {
            Box(Modifier.size(Dimens.ButtonHeight))
        }
    }
}

@Composable
private fun AssistantMark() {
    IconDisc(Icons.Rounded.AutoAwesome, Spacing.X8 - Spacing.X1, AppTheme.extra.ai, MaterialTheme.colorScheme.onSecondary)
}

@Composable
internal fun AssistantPhotoMessage(
    text: String,
    time: String,
    analysis: String,
    modifier: Modifier = Modifier,
    dark: Boolean = false,
    loading: Boolean = false,
) {
    val colors = MaterialTheme.colorScheme
    val shape = MaterialTheme.shapes.large
    Column(modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        PhotoPlaceholder(
            modifier = Modifier.align(Alignment.End).widthIn(max = Spacing.X8 * 7)
                .fillMaxWidth().aspectRatio(if (loading) 224f / 150f else 224f / 140f),
            shape = shape,
            backgroundColor = if (dark) colors.onSurface.copy(alpha = 0.62f) else colors.surfaceVariant,
            iconColor = if (dark) colors.onPrimary.copy(alpha = 0.36f) else AppTheme.extra.subtle,
        )
        Surface(
            modifier = Modifier.align(Alignment.End).widthIn(max = Spacing.X8 * 8 + Spacing.X2),
            color = colors.primary,
            contentColor = colors.onPrimary,
            shape = shape,
        ) {
            Text(text, Modifier.padding(horizontal = Spacing.X4, vertical = Spacing.X3), style = MaterialTheme.typography.bodyMedium)
        }
        Text(
            time, Modifier.align(Alignment.End),
            style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted,
        )
        Row(
            modifier = Modifier.padding(start = Spacing.X2),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
        ) {
            AssistantMark()
            Column {
                Text(stringResource(R.string.assistant_name), style = MaterialTheme.typography.titleMedium)
                Text(analysis, style = MaterialTheme.typography.bodySmall, color = if (loading) AppTheme.extra.ai else AppTheme.extra.muted)
            }
        }
    }
}

@Composable
internal fun AssistantPanel(
    modifier: Modifier = Modifier,
    color: Color = MaterialTheme.colorScheme.surface,
    contentColor: Color = MaterialTheme.colorScheme.onSurface,
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(modifier.fillMaxWidth(), color = color, contentColor = contentColor, shape = MaterialTheme.shapes.large) {
        Column(Modifier.padding(Spacing.X4), verticalArrangement = Arrangement.spacedBy(Spacing.X2), content = content)
    }
}

@Composable
internal fun AssistantNotice(
    title: String,
    modifier: Modifier = Modifier,
    detail: String? = null,
    icon: ImageVector,
    tint: Color,
    color: Color,
) {
    Surface(modifier.fillMaxWidth(), color = color, shape = MaterialTheme.shapes.medium) {
        Row(
            modifier = Modifier.padding(Spacing.X4),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(icon, null, tint = tint, modifier = Modifier.size(Spacing.X5))
            Column {
                Text(title, style = MaterialTheme.typography.titleSmall, color = tint)
                if (detail != null) Text(detail, style = MaterialTheme.typography.bodySmall, color = tint)
            }
        }
    }
}

@Composable
internal fun AssistantOutlinedAction(title: String, icon: ImageVector, onClick: () -> Unit, modifier: Modifier = Modifier) {
    OutlinedButton(
        onClick = onClick,
        modifier = modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight),
        shape = ButtonShape,
        contentPadding = PaddingValues(horizontal = Spacing.X2, vertical = Spacing.X2),
    ) {
        Row(
            horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            val tint = MaterialTheme.colorScheme.onSurface
            Icon(icon, null, modifier = Modifier.size(Spacing.X4), tint = tint)
            Text(title, style = MaterialTheme.typography.titleSmall, color = tint, textAlign = TextAlign.Center)
        }
    }
}

@Composable
internal fun AssistantComposer(
    input: String,
    onInput: (String) -> Unit,
    onCamera: () -> Unit,
    onSend: () -> Unit,
    enabled: Boolean = true,
) {
    val colors = MaterialTheme.colorScheme
    val muted = AppTheme.extra.muted
    val hint = stringResource(if (enabled) R.string.assistant_composer_hint else R.string.assistant_loading_wait)
    Surface(Modifier.imePadding(), color = colors.surface) {
        InventoryFooter(hint = null) {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                BasicTextField(
                    value = input, onValueChange = onInput, enabled = enabled, singleLine = true,
                    modifier = Modifier.weight(1f).semantics { contentDescription = hint },
                    textStyle = MaterialTheme.typography.bodyLarge.copy(color = colors.onSurface),
                    cursorBrush = SolidColor(colors.primary),
                    decorationBox = { inner ->
                        Row(
                            modifier = Modifier.heightIn(min = Dimens.ButtonHeight).clip(PillShape)
                                .background(if (enabled) AppTheme.extra.fill else colors.background),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            if (enabled) {
                                IconButton(onClick = onCamera) {
                                    Icon(Icons.Rounded.CameraAlt, stringResource(R.string.assistant_capture), tint = muted)
                                }
                            }
                            Box(Modifier.weight(1f).padding(start = if (enabled) Spacing.X1 else Spacing.X5, end = Spacing.X3)) {
                                if (input.isEmpty()) {
                                    Text(
                                        hint, style = MaterialTheme.typography.bodyLarge,
                                        color = if (enabled) muted else AppTheme.extra.subtle,
                                    )
                                }
                                inner()
                            }
                        }
                    },
                )
                IconButton(
                    onClick = onSend,
                    enabled = enabled && input.isNotBlank(),
                    modifier = Modifier.background(if (enabled) AppTheme.extra.ai else colors.outline, CircleShape),
                ) {
                    Icon(
                        Icons.AutoMirrored.Rounded.Send, stringResource(R.string.assistant_send),
                        tint = if (enabled) colors.onSecondary else AppTheme.extra.subtle,
                    )
                }
            }
        }
    }
}
