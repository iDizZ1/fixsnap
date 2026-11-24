package com.example.fixsnap.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.Spacing

enum class EmptyStateButtonStyle {
    PRIMARY,
    SECONDARY,
    AI,
}

@Composable
fun EmptyStateCard(
    title: String,
    subtitle: String,
    buttonText: String,
    onButtonClick: () -> Unit,
    icon: ImageVector,
    modifier: Modifier = Modifier,
    iconTintColor: Color = MaterialTheme.colorScheme.primary,
    iconBgColor: Color = MaterialTheme.colorScheme.primaryContainer,
    buttonStyle: EmptyStateButtonStyle = EmptyStateButtonStyle.SECONDARY,
) {
    Surface(
        modifier = modifier
            .fillMaxWidth(),
        shape = AppShapes.medium,
        color = MaterialTheme.colorScheme.background,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(Spacing.X6),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Column(
                modifier = Modifier
                    .size(56.dp)
                    .clip(CircleShape)
                    .background(iconBgColor),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = androidx.compose.foundation.layout.Arrangement.Center,
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = iconTintColor,
                    modifier = Modifier.size(28.dp),
                )
            }

            Spacer(modifier = Modifier.height(Spacing.X4))

            Text(
                text = title,
                style = MaterialTheme.typography.titleLarge,
                color = MaterialTheme.colorScheme.onBackground,
                textAlign = TextAlign.Center,
            )

            Spacer(modifier = Modifier.height(Spacing.X2))

            Text(
                text = subtitle,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )

            Spacer(modifier = Modifier.height(Spacing.X4))

            when (buttonStyle) {
                EmptyStateButtonStyle.PRIMARY -> {
                    PrimaryButton(
                        text = buttonText,
                        onClick = onButtonClick,
                        height = 42.dp,
                    )
                }
                EmptyStateButtonStyle.SECONDARY -> {
                    SecondaryButton(
                        text = buttonText,
                        onClick = onButtonClick,
                        height = 42.dp,
                    )
                }
                EmptyStateButtonStyle.AI -> {
                    AiButton(
                        text = buttonText,
                        onClick = onButtonClick,
                        height = 42.dp,
                    )
                }
            }
        }
    }
}
