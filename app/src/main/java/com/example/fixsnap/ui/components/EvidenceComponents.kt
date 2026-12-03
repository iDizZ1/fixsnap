package com.example.fixsnap.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import com.example.fixsnap.ui.theme.ButtonShape
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
internal fun EvidenceSheet(
    title: String,
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    Surface(
        modifier = modifier.fillMaxWidth().semantics { paneTitle = title },
        shape = RoundedCornerShape(topStart = Spacing.X8, topEnd = Spacing.X8),
        color = colors.surface,
        contentColor = colors.onSurface,
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().verticalScroll(rememberScrollState())
                .padding(horizontal = Dimens.ScreenPadding)
                .padding(top = Spacing.X2, bottom = Spacing.X6),
        ) {
            Spacer(
                Modifier.align(Alignment.CenterHorizontally).width(Dimens.ButtonHeight).height(Spacing.X1)
                    .clip(PillShape).background(colors.outline),
            )
            Spacer(Modifier.height(Spacing.X4))
            content()
        }
    }
}

@Composable
internal fun EvidenceThumbnail(
    modifier: Modifier = Modifier,
    timestamp: String? = null,
) {
    Box(modifier) {
        PhotoPlaceholder(Modifier.matchParentSize())
        if (timestamp != null) {
            Text(
                text = timestamp,
                modifier = Modifier.align(Alignment.BottomCenter).padding(Spacing.X1)
                    .clip(PillShape).background(MaterialTheme.colorScheme.onSurface.copy(alpha = 0.68f))
                    .padding(horizontal = Spacing.X2, vertical = Spacing.X1 / 2),
                color = MaterialTheme.colorScheme.onPrimary,
                style = MaterialTheme.typography.labelSmall,
                textAlign = TextAlign.Center,
            )
        }
    }
}

@Composable
internal fun EvidenceActionRow(
    secondaryLabel: String,
    primaryLabel: String,
    onSecondary: () -> Unit,
    onPrimary: () -> Unit,
    modifier: Modifier = Modifier,
    secondaryIcon: ImageVector? = null,
    primaryIcon: ImageVector? = null,
    primaryColor: Color = MaterialTheme.colorScheme.primary,
) {
    val colors = MaterialTheme.colorScheme
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X4),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        val contentPadding = PaddingValues(horizontal = Spacing.X2, vertical = Spacing.X2)
        OutlinedButton(
            onClick = onSecondary,
            modifier = Modifier.weight(1f).heightIn(min = Dimens.ButtonHeight),
            shape = ButtonShape,
            colors = ButtonDefaults.outlinedButtonColors(contentColor = colors.onSurface),
            contentPadding = contentPadding,
        ) {
            EvidenceActionLabel(secondaryLabel, secondaryIcon)
        }
        Button(
            onClick = onPrimary,
            modifier = Modifier.weight(1f).heightIn(min = Dimens.ButtonHeight),
            shape = ButtonShape,
            colors = ButtonDefaults.buttonColors(containerColor = primaryColor, contentColor = colors.onPrimary),
            contentPadding = contentPadding,
        ) {
            EvidenceActionLabel(primaryLabel, primaryIcon)
        }
    }
}

@Composable
private fun EvidenceActionLabel(label: String, icon: ImageVector?) {
    if (icon != null) {
        Icon(icon, null, modifier = Modifier.size(Spacing.X4))
        Spacer(Modifier.width(Spacing.X2))
    }
    Text(label, style = MaterialTheme.typography.titleSmall, textAlign = TextAlign.Center)
}
