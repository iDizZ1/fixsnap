package com.example.fixsnap.ui.components

import androidx.annotation.ArrayRes
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringArrayResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.Dp
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing
import java.util.Locale

private val InventoryLocale = Locale.forLanguageTag("ru")

@Composable
internal fun inventoryQuantityString(@ArrayRes resource: Int, count: Int): String {
    // Формы в ресурсах перечислены в порядке: один, несколько, много.
    val lastDigit = count % 10
    val form = when {
        count % 100 in 11..14 -> 2
        lastDigit == 1 -> 0
        lastDigit in 2..4 -> 1
        else -> 2
    }
    return String.format(InventoryLocale, stringArrayResource(resource)[form], count)
}

@Composable
internal fun InventoryFooter(hint: String?, content: @Composable () -> Unit) {
    Surface(color = MaterialTheme.colorScheme.surface) {
        Column(Modifier.fillMaxWidth()) {
            HorizontalDivider(color = AppTheme.extra.line)
            Column(
                modifier = Modifier.padding(horizontal = Spacing.X4, vertical = Spacing.X2),
                verticalArrangement = Arrangement.spacedBy(Spacing.X2),
            ) {
                if (hint != null) {
                    Text(
                        text = hint,
                        modifier = Modifier.fillMaxWidth(),
                        style = MaterialTheme.typography.bodySmall,
                        color = AppTheme.extra.muted,
                        textAlign = TextAlign.Center,
                    )
                }
                content()
            }
        }
    }
}

@Composable
internal fun Modifier.inventoryDashedBorder(radius: Dp): Modifier {
    val color = AppTheme.extra.subtle
    val stroke = with(LocalDensity.current) { (Spacing.X1 / 3).toPx() }
    val dash = with(LocalDensity.current) { Spacing.X2.toPx() }
    return drawBehind {
        val inset = stroke / 2
        drawRoundRect(
            color = color,
            topLeft = Offset(inset, inset),
            size = Size(size.width - stroke, size.height - stroke),
            cornerRadius = CornerRadius(radius.toPx()),
            style = Stroke(width = stroke, pathEffect = PathEffect.dashPathEffect(floatArrayOf(dash, dash))),
        )
    }
}

@Preview(showBackground = true, widthDp = 390)
@Composable
private fun InventoryFooterPreview() {
    FixsnapTheme {
        InventoryFooter(hint = null) {
            PrimaryButton(text = androidx.compose.ui.res.stringResource(com.example.fixsnap.R.string.room_confirm_all), onClick = {})
        }
    }
}
