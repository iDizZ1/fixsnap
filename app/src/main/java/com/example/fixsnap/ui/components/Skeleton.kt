package com.example.fixsnap.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.Spacing

val SkeletonColor = Color(0xFFE8EAF1)

@Composable
fun SkeletonBox(
    modifier: Modifier = Modifier,
    cornerRadius: Dp = 6.dp,
) {
    Box(
        modifier = modifier
            .clip(RoundedCornerShape(cornerRadius))
            .background(SkeletonColor),
    )
}

@Composable
fun SkeletonListCard(
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = AppShapes.medium,
        color = Color(0xFFF4F5F9),
    ) {
        Column(modifier = Modifier.padding(Spacing.X4)) {
            repeat(3) { index ->
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(vertical = Spacing.X2),
                ) {
                    SkeletonBox(
                        modifier = Modifier.size(48.dp),
                        cornerRadius = 12.dp,
                    )
                    Spacer(modifier = Modifier.width(Spacing.X3))
                    Column {
                        SkeletonBox(
                            modifier = Modifier
                                .width(150.dp)
                                .height(12.dp),
                        )
                        Spacer(modifier = Modifier.height(Spacing.X2))
                        SkeletonBox(
                            modifier = Modifier
                                .width(96.dp)
                                .height(10.dp),
                        )
                    }
                }
                if (index < 2) {
                    Spacer(modifier = Modifier.height(Spacing.X2))
                }
            }
        }
    }
}
