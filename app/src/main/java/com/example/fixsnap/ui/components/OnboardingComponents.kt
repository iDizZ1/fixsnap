package com.example.fixsnap.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.Backspace
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowLeft
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.Dp
import com.example.fixsnap.R
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.Spacing

@Composable
internal fun EntryPage(
    modifier: Modifier = Modifier,
    footer: @Composable () -> Unit = {},
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(modifier.fillMaxSize(), color = MaterialTheme.colorScheme.surface) {
        Column {
            Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState()), content = content)
            footer()
        }
    }
}

@Composable
internal fun EntryHeader(title: String, onBack: () -> Unit) {
    IconButton(onClick = onBack) {
        Icon(Icons.AutoMirrored.Rounded.KeyboardArrowLeft, stringResource(R.string.onboarding_back))
    }
    Spacer(Modifier.height(Spacing.X5))
    Text(title, style = MaterialTheme.typography.headlineLarge)
    Spacer(Modifier.height(Spacing.X2))
}

@Composable
internal fun IconDisc(icon: ImageVector, size: Dp, background: Color, tint: Color) {
    Box(Modifier.size(size).background(background, CircleShape), contentAlignment = Alignment.Center) {
        Icon(icon, null, Modifier.size(size / 2), tint = tint)
    }
}

@Composable
internal fun TwoToneTitle(title: String, accent: String) {
    Text(title, style = MaterialTheme.typography.headlineLarge)
    Text(accent, style = MaterialTheme.typography.headlineLarge, color = MaterialTheme.colorScheme.primary)
}

@Composable
internal fun OnboardingBackdrop(content: @Composable BoxScope.() -> Unit) {
    Box(Modifier.fillMaxWidth().clip(androidx.compose.ui.graphics.RectangleShape).background(MaterialTheme.colorScheme.primaryContainer.copy(alpha = .72f))) {
        Spacer(Modifier.align(Alignment.TopEnd).offset(x = Dimens.ButtonHeight, y = -Dimens.ButtonHeight)
            .size(Spacing.X8 * 5).background(MaterialTheme.colorScheme.primary.copy(alpha = .055f), CircleShape))
        content()
    }
}

@Composable
internal fun SignatureRow(initials: String, title: String, detail: String, color: Color) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Avatar(initials, backgroundColor = color)
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleSmall)
            Text(detail, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
        IconDisc(Icons.Rounded.Check, Dimens.ChipHeight, AppTheme.extra.successLight, AppTheme.extra.success)
    }
}

@Composable
internal fun FieldBox(active: Boolean, modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    val outline = if (active) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline
    Box(modifier.height(Dimens.ButtonHeightLarge).border(if (active) Spacing.X1 / 2 else Spacing.X1 / 4, outline, AppShapes.small)
        .padding(horizontal = Spacing.X4), contentAlignment = Alignment.CenterStart) { content() }
}

@Composable
internal fun CodeCells(code: String, expired: Boolean) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center) {
        repeat(6) { index ->
            if (index > 0) Spacer(Modifier.width(if (index == 3) Spacing.X5 else Spacing.X2))
            val active = index == code.length && !expired
            val border = when {
                expired -> MaterialTheme.colorScheme.error
                active -> MaterialTheme.colorScheme.primary
                else -> MaterialTheme.colorScheme.outline
            }
            Box(Modifier.weight(1f, fill = false).width(Dimens.ButtonHeight - Spacing.X1).height(Dimens.ButtonHeightLarge)
                .border(if (active || expired) Spacing.X1 / 2 else Spacing.X1 / 4, border, AppShapes.small), contentAlignment = Alignment.Center) {
                if (active) Spacer(Modifier.width(Spacing.X1 / 2).height(Spacing.X6).background(border))
                else Text(code.getOrNull(index)?.toString().orEmpty(), style = MaterialTheme.typography.headlineLarge)
            }
        }
    }
}

@Composable
internal fun NumberPad(onKey: (Char?) -> Unit) {
    val letters = listOf("", "", stringResource(R.string.onboarding_key_2), stringResource(R.string.onboarding_key_3), stringResource(R.string.onboarding_key_4), stringResource(R.string.onboarding_key_5), stringResource(R.string.onboarding_key_6), stringResource(R.string.onboarding_key_7), stringResource(R.string.onboarding_key_8), stringResource(R.string.onboarding_key_9))
    Column(Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.outline).padding(Spacing.X2),
        verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        listOf("123", "456", "789", " 0<").forEach { digits ->
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                digits.forEach { digit ->
                    val key = Modifier.weight(1f).height(Dimens.ButtonHeight)
                    when (digit) {
                        ' ' -> Spacer(key)
                        '<' -> Box(key.clickable { onKey(null) }, contentAlignment = Alignment.Center) {
                            Icon(Icons.AutoMirrored.Rounded.Backspace, stringResource(R.string.onboarding_erase))
                        }
                        else -> Column(key.background(MaterialTheme.colorScheme.surface, AppShapes.extraSmall).clickable { onKey(digit) },
                            horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                            Text(digit.toString(), style = MaterialTheme.typography.headlineMedium.copy(fontWeight = androidx.compose.ui.text.font.FontWeight.Normal))
                            val label = letters[digit.digitToInt()]
                            if (label.isNotEmpty()) Text(label, style = MaterialTheme.typography.labelSmall)
                        }
                    }
                }
            }
        }
    }
}
