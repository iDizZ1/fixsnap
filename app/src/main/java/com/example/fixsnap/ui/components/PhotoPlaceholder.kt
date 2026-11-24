package com.example.fixsnap.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Image
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.unit.dp
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.AppTheme

@Composable
fun PhotoPlaceholder(
    modifier: Modifier = Modifier,
    shape: Shape = AppShapes.small,
    backgroundColor: Color = AppTheme.extra.fill,
    iconColor: Color = AppTheme.extra.subtle,
    overlay: @Composable (() -> Unit)? = null,
) {
    Box(
        modifier = modifier
            .clip(shape)
            .background(backgroundColor),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            imageVector = Icons.Rounded.Image,
            contentDescription = null,
            tint = iconColor,
            modifier = Modifier.size(32.dp),
        )
        if (overlay != null) {
            overlay()
        }
    }
}
