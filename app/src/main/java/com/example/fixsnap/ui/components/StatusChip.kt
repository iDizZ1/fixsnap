package com.example.fixsnap.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

enum class StatusChipStyle {
    GOOD,
    WORN,
    DAMAGED,
    AI,
    NEUTRAL,
    OVERLAY_DARK,
}

@Composable
fun StatusChip(
    text: String,
    modifier: Modifier = Modifier,
    style: StatusChipStyle = StatusChipStyle.GOOD,
    icon: ImageVector? = null,
    backgroundColor: Color? = null,
    textColor: Color? = null,
) {
    val (bgColor, txtColor) = when (style) {
        StatusChipStyle.GOOD -> Pair(AppTheme.extra.successLight, AppTheme.extra.success)
        StatusChipStyle.WORN -> Pair(AppTheme.extra.warningLight, AppTheme.extra.warning)
        StatusChipStyle.DAMAGED -> Pair(AppTheme.extra.dangerLight, MaterialTheme.colorScheme.error)
        StatusChipStyle.AI -> Pair(AppTheme.extra.aiLight, AppTheme.extra.ai)
        StatusChipStyle.NEUTRAL -> Pair(AppTheme.extra.fill, AppTheme.extra.muted)
        StatusChipStyle.OVERLAY_DARK -> Pair(Color.Black.copy(alpha = 0.6f), Color.White)
    }

    val finalBgColor = backgroundColor ?: bgColor
    val finalTextColor = textColor ?: txtColor

    Box(
        modifier = modifier
            .height(Dimens.ChipHeight)
            .clip(PillShape)
            .background(finalBgColor)
            .padding(horizontal = Spacing.X3),
        contentAlignment = Alignment.Center,
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (icon != null) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = finalTextColor,
                    modifier = Modifier.size(12.dp),
                )
                Spacer(modifier = Modifier.width(Spacing.X1))
            }
            Text(
                text = text,
                style = MaterialTheme.typography.labelMedium,
                color = finalTextColor,
            )
        }
    }
}
