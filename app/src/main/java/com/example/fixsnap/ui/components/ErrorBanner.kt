package com.example.fixsnap.ui.components

import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.material.icons.rounded.AccessTime
import androidx.compose.ui.res.stringResource
import com.example.fixsnap.R
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.Image
import androidx.compose.material.icons.rounded.WifiOff
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun OfflineBanner(
    title: String,
    subtitle: String,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = AppShapes.small,
        color = MaterialTheme.colorScheme.onBackground, // Ink #0E1525
    ) {
        Row(
            modifier = Modifier.padding(horizontal = Spacing.X3, vertical = Spacing.X2),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(
                imageVector = Icons.Rounded.WifiOff,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.surface,
                modifier = Modifier.size(Spacing.X5),
            )
            Spacer(modifier = Modifier.width(Spacing.X3))
            Column {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.surface,
                )
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.surface.copy(alpha = 0.7f),
                )
            }
        }
    }
}

@Composable
fun UploadErrorBanner(
    title: String,
    subtitle: String,
    actionText: String,
    onActionClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = AppShapes.small,
        color = AppTheme.extra.dangerLight,
    ) {
        Row(
            modifier = Modifier.padding(horizontal = Spacing.X3, vertical = Spacing.X2),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(
                imageVector = Icons.Rounded.Image,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.error,
                modifier = Modifier.size(24.dp),
            )
            Spacer(modifier = Modifier.width(Spacing.X3))
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.error,
                )
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                )
            }
            Spacer(modifier = Modifier.width(Spacing.X2))
            Text(
                text = actionText,
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.error,
                modifier = Modifier.clickable(onClick = onActionClick),
            )
        }
    }
}

@Composable
fun AiUnavailableBanner(
    title: String,
    body: String,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = AppShapes.small,
        color = AppTheme.extra.warningLight,
    ) {
        Row(
            modifier = Modifier.padding(horizontal = Spacing.X3, vertical = Spacing.X2),
            verticalAlignment = Alignment.Top,
        ) {
            Icon(
                imageVector = Icons.Rounded.AutoAwesome,
                contentDescription = null,
                tint = AppTheme.extra.warning,
                modifier = Modifier.size(24.dp),
            )
            Spacer(modifier = Modifier.width(Spacing.X3))
            Column {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleMedium,
                    color = AppTheme.extra.warning,
                )
                Text(
                    text = body,
                    style = MaterialTheme.typography.bodySmall,
                    color = AppTheme.extra.warning.copy(alpha = 0.9f),
                )
            }
        }
    }
}

@Composable
fun ExpiredInviteNotice(onRequest: () -> Unit, modifier: Modifier = Modifier) {
    Surface(modifier.fillMaxWidth(), shape = AppShapes.medium, color = MaterialTheme.colorScheme.background) {
        Row(Modifier.padding(Spacing.X3), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Rounded.AccessTime, null, tint = AppTheme.extra.muted)
            Spacer(Modifier.width(Spacing.X2))
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(stringResource(R.string.error_invite_expired_subtitle), Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                    Text(stringResource(R.string.error_request), Modifier.clickable(onClick = onRequest), color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.labelMedium)
                }
                Text(stringResource(R.string.error_invite_expired_hint), style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

@Composable
fun InvalidSmsCode(code: String, modifier: Modifier = Modifier) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            code.forEach { digit ->
                Box(
                    Modifier.size(38.dp, 48.dp).border(1.dp, MaterialTheme.colorScheme.error, AppShapes.small),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(digit.toString(), style = MaterialTheme.typography.headlineMedium)
                }
            }
        }
        Text(stringResource(R.string.error_invalid_sms_attempts), color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
    }
}
