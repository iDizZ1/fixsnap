package com.example.fixsnap.feature.errors

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AccessTime
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material.icons.rounded.MoreHoriz
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Upload
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.AppBottomBar
import com.example.fixsnap.ui.components.OfflineBanner
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun ErrorsScreen(
    state: ErrorsUiState,
    onAction: (ErrorsAction) -> Unit,
    modifier: Modifier = Modifier,
) {
    Scaffold(
        modifier = modifier.fillMaxSize(),
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(56.dp)
                    .background(MaterialTheme.colorScheme.background)
                    .padding(horizontal = Spacing.X2),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                IconButton(onClick = { onAction(ErrorsAction.OnBackClick) }) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Rounded.ArrowBack,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onBackground,
                    )
                }

                Text(
                    text = state.roomName,
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onBackground,
                )

                IconButton(onClick = { onAction(ErrorsAction.OnMoreClick) }) {
                    Icon(
                        imageVector = Icons.Rounded.MoreHoriz,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onBackground,
                    )
                }
            }
        },
        bottomBar = {
            AppBottomBar(
                selectedTab = state.selectedTab,
                onTabSelected = { onAction(ErrorsAction.OnTabSelected(it)) },
                onCameraClick = { onAction(ErrorsAction.OnCameraClick) },
            )
        },
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = Dimens.ScreenPadding, vertical = Spacing.X2),
            verticalArrangement = Arrangement.spacedBy(Spacing.X4),
        ) {
            // Offline banner
            if (state.isOffline) {
                OfflineBanner(
                    title = stringResource(R.string.n15d_offline_banner_title),
                    subtitle = stringResource(R.string.n15d_offline_banner_subtitle),
                )
            }

            // Items section header
            Row(
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = stringResource(R.string.n15d_items_header),
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onBackground,
                )
                Spacer(modifier = Modifier.width(Spacing.X2))
                Box(
                    modifier = Modifier
                        .clip(PillShape)
                        .background(AppTheme.extra.fill)
                        .padding(horizontal = Spacing.X2, vertical = 2.dp),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        text = state.totalItemsCount.toString(),
                        style = MaterialTheme.typography.labelMedium,
                        color = AppTheme.extra.muted,
                    )
                }
            }

            // 2x2 Grid of Items
            Column(
                verticalArrangement = Arrangement.spacedBy(Spacing.X3),
            ) {
                val itemsChunked = state.items.chunked(2)
                for (rowItems in itemsChunked) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
                    ) {
                        for (item in rowItems) {
                            ErrorItemCard(
                                item = item,
                                onRetryClick = { onAction(ErrorsAction.OnRetryItemClick(item.id)) },
                                modifier = Modifier.weight(1f),
                            )
                        }
                        if (rowItems.size == 1) {
                            Spacer(modifier = Modifier.weight(1f))
                        }
                    }
                }
            }

            // Upload pending card
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = AppShapes.medium,
                color = MaterialTheme.colorScheme.surface,
                border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
            ) {
                Row(
                    modifier = Modifier.padding(Spacing.X4),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Box(
                        modifier = Modifier
                            .size(Spacing.X8)
                            .clip(CircleShape)
                            .background(MaterialTheme.colorScheme.primaryContainer),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(
                            imageVector = Icons.Rounded.Upload,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(18.dp),
                        )
                    }

                    Spacer(modifier = Modifier.width(Spacing.X3))

                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = stringResource(R.string.n15d_upload_pending_title),
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                        Text(
                            text = stringResource(R.string.n15d_upload_pending_subtitle),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )

                        Spacer(modifier = Modifier.height(Spacing.X2))

                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            val progress = if (state.totalPendingUploads > 0) {
                                state.uploadedPendingCount.toFloat() / state.totalPendingUploads
                            } else 0f

                            LinearProgressIndicator(
                                progress = { progress },
                                drawStopIndicator = {},
                                modifier = Modifier
                                    .weight(1f)
                                    .height(6.dp)
                                    .clip(RoundedCornerShape(3.dp)),
                                color = MaterialTheme.colorScheme.primary,
                                trackColor = AppTheme.extra.fill,
                            )

                            Spacer(modifier = Modifier.width(Spacing.X2))

                            Text(
                                text = stringResource(R.string.n15d_upload_progress, state.uploadedPendingCount, state.totalPendingUploads),
                                style = MaterialTheme.typography.labelSmall,
                                color = AppTheme.extra.muted,
                            )
                        }
                    }
                }
            }

            // Failed upload toast/banner
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = AppShapes.small,
                color = AppTheme.extra.dangerLight,
            ) {
                Row(
                    modifier = Modifier.padding(Spacing.X3),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(
                        imageVector = Icons.Rounded.Warning,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.error,
                        modifier = Modifier.size(20.dp),
                    )
                    Spacer(modifier = Modifier.width(Spacing.X3))
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = stringResource(R.string.n15d_upload_failed_title),
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.error,
                        )
                        Text(
                            text = stringResource(R.string.n15d_upload_failed_subtitle),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.error,
                        )
                    }
                    Text(
                        text = stringResource(R.string.error_retry),
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.error,
                        modifier = Modifier.clickable { onAction(ErrorsAction.OnRetryFailedUploadsClick) },
                    )
                }
            }

            Spacer(modifier = Modifier.height(Spacing.X4))
        }
    }
}

@Composable
private fun ErrorItemCard(
    item: ErrorItemUiState,
    onRetryClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier,
        shape = AppShapes.medium,
        color = MaterialTheme.colorScheme.surface,
    ) {
        Column(
            modifier = Modifier.padding(Spacing.X2),
        ) {
            PhotoPlaceholder(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(92.dp),
                shape = AppShapes.small,
                overlay = {
                    when (item.status) {
                        ItemUploadStatus.WAITING_NETWORK -> {
                            Box(
                                modifier = Modifier.fillMaxSize(),
                                contentAlignment = Alignment.TopStart,
                            ) {
                                Box(
                                    modifier = Modifier
                                        .padding(Spacing.X2)
                                        .clip(PillShape)
                                        .background(MaterialTheme.colorScheme.onSurface.copy(alpha = 0.6f))
                                        .padding(horizontal = 8.dp, vertical = 4.dp),
                                    contentAlignment = Alignment.Center,
                                ) {
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        Icon(
                                            imageVector = Icons.Rounded.AccessTime,
                                            contentDescription = null,
                                            tint = MaterialTheme.colorScheme.surface,
                                            modifier = Modifier.size(12.dp),
                                        )
                                        Spacer(modifier = Modifier.width(4.dp))
                                        Text(
                                            text = stringResource(R.string.n15d_status_waiting_network),
                                            style = MaterialTheme.typography.labelSmall,
                                            color = MaterialTheme.colorScheme.surface,
                                        )
                                    }
                                }
                            }
                        }
                        ItemUploadStatus.ERROR -> {
                            Box(
                                modifier = Modifier
                                    .fillMaxSize()
                                    .background(AppTheme.extra.dangerLight.copy(alpha = 0.6f)),
                                contentAlignment = Alignment.Center,
                            ) {
                                Box(
                                    modifier = Modifier
                                        .size(36.dp)
                                        .clip(CircleShape)
                                        .background(MaterialTheme.colorScheme.surface)
                                        .clickable(onClick = onRetryClick),
                                    contentAlignment = Alignment.Center,
                                ) {
                                    Icon(
                                        imageVector = Icons.Rounded.Refresh,
                                        contentDescription = null,
                                        tint = MaterialTheme.colorScheme.error,
                                        modifier = Modifier.size(20.dp),
                                    )
                                }
                            }
                        }
                        else -> {}
                    }
                },
            )

            Spacer(modifier = Modifier.height(Spacing.X2))

            Text(
                text = item.name,
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.onSurface,
            )

            Spacer(modifier = Modifier.height(Spacing.X1))

            when (item.status) {
                ItemUploadStatus.UPLOADED -> {
                    StatusChip(
                        text = stringResource(R.string.n15d_status_uploaded),
                        style = StatusChipStyle.GOOD,
                    )
                }
                ItemUploadStatus.WAITING_NETWORK -> {
                    if (item.queueText != null) {
                        StatusChip(
                            text = item.queueText,
                            style = StatusChipStyle.NEUTRAL,
                        )
                    }
                }
                ItemUploadStatus.ERROR -> {
                    Text(
                        text = item.errorText ?: stringResource(R.string.n15d_status_error_retry),
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.error,
                        modifier = Modifier.clickable(onClick = onRetryClick),
                    )
                }
            }
        }
    }
}

@Preview(name = "n15d · Ошибки: офлайн и загрузка", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
fun ErrorsScreenPreview() {
    FixsnapTheme {
        ErrorsScreen(
            state = ErrorsPreviewData.defaultState(),
            onAction = {},
        )
    }
}
