package com.example.fixsnap.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.LocationOn
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.ButtonShape
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
internal fun NewPropertyWizard(
    step: Int,
    onClose: () -> Unit,
    modifier: Modifier = Modifier,
    footer: @Composable ColumnScope.() -> Unit,
    content: @Composable ColumnScope.() -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column(Modifier.imePadding()) {
            NewPropertyWizardHeader(step, onClose)
            Column(
                Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding).padding(top = Spacing.X5, bottom = Spacing.X2),
                content = content,
            )
            InventoryFooter(hint = null) { Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2), content = footer) }
        }
    }
}

@Composable
private fun NewPropertyWizardHeader(step: Int, onClose: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val sideWidth = Dimens.ButtonHeight + Spacing.X4
    Column {
        Row(Modifier.fillMaxWidth().heightIn(min = Dimens.ButtonHeight), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.width(sideWidth), contentAlignment = Alignment.CenterStart) {
                IconButton(onClick = onClose) { Icon(Icons.Rounded.Close, stringResource(R.string.newproperty_close)) }
            }
            Text(
                stringResource(if (step == 4) R.string.newproperty_invite else R.string.newproperty_title),
                Modifier.weight(1f), style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center,
            )
            Text(
                stringResource(R.string.newproperty_step, step), Modifier.width(sideWidth).padding(end = Spacing.X4),
                color = AppTheme.extra.muted, style = AppText.Text13, textAlign = TextAlign.End,
            )
        }
        Row(
            Modifier.fillMaxWidth().padding(horizontal = Dimens.ScreenPadding).padding(top = Spacing.X1),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X1 + Spacing.X1 / 2),
        ) {
            repeat(4) { index ->
                val color = if (index < step) colors.primary else colors.outline
                Box(Modifier.weight(1f).height(Spacing.X1).background(color, PillShape))
            }
        }
    }
}

@Composable
internal fun NewPropertyHeading(title: String, detail: String, centered: Boolean = false) {
    val align = if (centered) TextAlign.Center else TextAlign.Start
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
        Text(title, Modifier.fillMaxWidth(), style = MaterialTheme.typography.headlineMedium, textAlign = align)
        Text(detail, Modifier.fillMaxWidth(), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted, textAlign = align)
    }
}

@Composable
internal fun NewPropertyField(
    label: String,
    value: String,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier,
    icon: ImageVector? = null,
    suffix: String? = null,
    highlighted: Boolean = false,
    keyboardType: KeyboardType = KeyboardType.Text,
) {
    val colors = MaterialTheme.colorScheme
    Column(modifier, verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
        NewPropertyFieldLabel(label)
        BasicTextField(
            value = value, onValueChange = onValueChange, singleLine = true,
            modifier = Modifier.fillMaxWidth().semantics { contentDescription = label },
            textStyle = MaterialTheme.typography.titleMedium.copy(color = colors.onSurface),
            cursorBrush = SolidColor(colors.primary),
            keyboardOptions = KeyboardOptions(keyboardType = keyboardType),
            decorationBox = { input ->
                NewPropertyFieldFrame(highlighted) {
                    if (icon != null) Icon(icon, null, Modifier.size(Spacing.X5), tint = AppTheme.extra.muted)
                    Box(Modifier.weight(1f)) { input() }
                    if (suffix != null) Text(suffix, style = MaterialTheme.typography.titleMedium, color = AppTheme.extra.muted)
                }
            },
        )
    }
}

@Composable
internal fun NewPropertyFieldLabel(text: String) {
    Text(text, Modifier.padding(start = Spacing.X1 / 2), style = AppText.Text13, color = AppTheme.extra.muted)
}

@Composable
internal fun NewPropertyFieldFrame(
    highlighted: Boolean = false,
    content: @Composable androidx.compose.foundation.layout.RowScope.() -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    Surface(
        Modifier.fillMaxWidth(), shape = ButtonShape, color = colors.surface, contentColor = colors.onSurface,
        border = BorderStroke(if (highlighted) Spacing.X1 / 3 else Spacing.X1 / 4, if (highlighted) colors.primary else colors.outline),
    ) {
        Row(
            Modifier.heightIn(min = Dimens.ButtonHeight + Spacing.X1).padding(horizontal = Spacing.X4),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
            content = content,
        )
    }
}

@Composable
internal fun NewPropertyInfo(title: String?, detail: String, icon: ImageVector, emphasized: Boolean) {
    val colors = MaterialTheme.colorScheme
    val extra = AppTheme.extra
    Surface(
        Modifier.fillMaxWidth(), shape = MaterialTheme.shapes.medium,
        color = if (emphasized) colors.primaryContainer else colors.surface, contentColor = colors.onSurface,
    ) {
        Row(
            Modifier.padding(horizontal = Spacing.X3, vertical = Spacing.X2 + Spacing.X1),
            verticalAlignment = if (title == null) Alignment.CenterVertically else Alignment.Top,
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        ) {
            if (emphasized) {
                Icon(icon, null, Modifier.size(Spacing.X4), tint = colors.primary)
            } else {
                IconDisc(icon, Spacing.X8, extra.warningLight, extra.warning)
            }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                if (title != null) Text(title, style = MaterialTheme.typography.titleMedium)
                Text(
                    detail,
                    style = if (emphasized) AppText.Text13 else MaterialTheme.typography.bodySmall,
                    color = if (emphasized) colors.onSurface else extra.muted,
                )
            }
        }
    }
}

@Preview(showBackground = true, widthDp = 390, heightDp = 360)
@Composable
private fun NewPropertyComponentsPreview() {
    FixsnapTheme {
        NewPropertyWizard(1, {}, footer = { PrimaryButton(stringResource(R.string.onboarding_next), {}) }) {
            NewPropertyHeading(stringResource(R.string.newproperty_address_heading), stringResource(R.string.newproperty_address_hint))
            NewPropertyField(stringResource(R.string.newproperty_address), "", {}, icon = Icons.Rounded.LocationOn, highlighted = true)
            NewPropertyInfo(null, stringResource(R.string.newproperty_city_hint), Icons.Rounded.LocationOn, emphasized = true)
        }
    }
}
