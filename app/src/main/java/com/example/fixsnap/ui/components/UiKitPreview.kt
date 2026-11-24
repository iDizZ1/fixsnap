package com.example.fixsnap.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.Description
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.Image
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.LocationOn
import androidx.compose.material.icons.rounded.Notifications
import androidx.compose.material.icons.rounded.Person
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Security
import androidx.compose.material.icons.rounded.Shield
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material.icons.rounded.WifiOff
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

import com.example.fixsnap.R
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Palette
import com.example.fixsnap.ui.theme.Spacing

/**
 * Кадр 00 · UI-кит (Спецификация)
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun UiKitContent(modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier
            .fillMaxWidth()
            .background(Color.White),
        color = Color.White,
    ) {
        Column(
            modifier = Modifier
                .padding(40.dp)
                .verticalScroll(rememberScrollState()),
        ) {
            Text(
                text = stringResource(R.string.uikit_title),
                style = MaterialTheme.typography.headlineLarge,
                color = MaterialTheme.colorScheme.onBackground,
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = stringResource(R.string.uikit_subtitle),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            Spacer(modifier = Modifier.height(32.dp))

            // ЦВЕТА
            Text(
                text = stringResource(R.string.uikit_section_colors),
                style = MaterialTheme.typography.bodySmall.copy(
                    fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
                    letterSpacing = 1.sp,
                ),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(modifier = Modifier.height(16.dp))

            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                ColorSwatch("Primary", Palette.Primary, "#2F5BFF")
                ColorSwatch("Primary Light", Palette.PrimaryLight, "#E8EEFF")
                ColorSwatch("AI", Palette.Ai, "#7B4DFF")
                ColorSwatch("AI Light", Palette.AiLight, "#F1ECFF")
                ColorSwatch("Ink", Palette.Ink, "#0E1525")
                ColorSwatch("Muted", Palette.Muted, "#6B7385")
                ColorSwatch("Success", Palette.Success, "#12A150")
                ColorSwatch("Warning", Palette.Warning, "#D97F00")
                ColorSwatch("Danger", Palette.Danger, "#E5484D")
                ColorSwatch("Background", Palette.Background, "#F4F5F9")
                ColorSwatch("Line", Palette.Line, "#E3E6EE")
                ColorSwatch("Detect", Palette.Detect, "#3DDC97")
            }

            Spacer(modifier = Modifier.height(32.dp))

            Row(modifier = Modifier.fillMaxWidth()) {
                // ТИПОГРАФИКА
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = stringResource(R.string.uikit_section_typography),
                        style = MaterialTheme.typography.bodySmall.copy(
                            fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
                        ),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(modifier = Modifier.height(16.dp))
                    Text("H1 · 28 / ExtraBold", style = MaterialTheme.typography.headlineLarge)
                    Spacer(modifier = Modifier.height(12.dp))
                    Text("H2 · 22 / ExtraBold", style = MaterialTheme.typography.headlineMedium)
                    Spacer(modifier = Modifier.height(12.dp))
                    Text("H3 · 17 / SemiBold", style = MaterialTheme.typography.titleLarge)
                    Spacer(modifier = Modifier.height(12.dp))
                    Text("Body · 15 / Regular", style = MaterialTheme.typography.bodyLarge)
                    Spacer(modifier = Modifier.height(12.dp))
                    Text("Caption · 12 / Medium", style = MaterialTheme.typography.bodySmall)
                }

                Spacer(modifier = Modifier.width(24.dp))

                // КОМПОНЕНТЫ
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = stringResource(R.string.uikit_section_components),
                        style = MaterialTheme.typography.bodySmall.copy(
                            fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
                        ),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(modifier = Modifier.height(16.dp))

                    PrimaryButton(
                        text = stringResource(R.string.uikit_primary_button),
                        onClick = {},
                        height = 52.dp,
                    )
                    Spacer(modifier = Modifier.height(12.dp))

                    Row(modifier = Modifier.fillMaxWidth()) {
                        SecondaryButton(
                            text = stringResource(R.string.uikit_secondary_button),
                            onClick = {},
                            modifier = Modifier.weight(1f),
                            height = 48.dp,
                        )
                        Spacer(modifier = Modifier.width(10.dp))
                        AiButton(
                            text = stringResource(R.string.uikit_ai_button),
                            onClick = {},
                            modifier = Modifier.weight(1f),
                            height = 48.dp,
                        )
                    }

                    Spacer(modifier = Modifier.height(16.dp))

                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        StatusChip(
                            text = stringResource(R.string.uikit_status_good),
                            style = StatusChipStyle.GOOD,
                        )
                        StatusChip(
                            text = stringResource(R.string.uikit_status_worn),
                            style = StatusChipStyle.WORN,
                        )
                        StatusChip(
                            text = stringResource(R.string.uikit_status_damaged),
                            style = StatusChipStyle.DAMAGED,
                        )
                        StatusChip(
                            text = stringResource(R.string.uikit_status_ai_percentage),
                            style = StatusChipStyle.AI,
                        )
                    }

                    Spacer(modifier = Modifier.height(16.dp))

                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Avatar(initials = "ИП", backgroundColor = Palette.Primary)
                        Spacer(modifier = Modifier.width(8.dp))
                        Avatar(initials = "АК", backgroundColor = Palette.Ai)
                        Spacer(modifier = Modifier.width(16.dp))
                        TimestampBadge(timestamp = "20.10.2026 · 14:32:07")
                    }
                }
            }
        }
    }
}

@Composable
private fun ColorSwatch(name: String, color: Color, hex: String) {
    Column {
        Box(
            modifier = Modifier
                .size(width = 104.dp, height = 56.dp)
                .clip(RoundedCornerShape(12.dp))
                .background(color)
                .border(1.dp, Palette.Line, RoundedCornerShape(12.dp)),
        )
        Spacer(modifier = Modifier.height(6.dp))
        Text(text = name, style = MaterialTheme.typography.labelMedium)
        Text(text = hex, style = MaterialTheme.typography.labelSmall, color = Palette.Muted)
    }
}

/**
 * Кадр n15k · Служебные состояния (Спецификация)
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ServiceStatesContent(modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier
            .fillMaxWidth()
            .background(Color.White),
        color = Color.White,
    ) {
        Column(
            modifier = Modifier
                .padding(40.dp)
                .verticalScroll(rememberScrollState()),
        ) {
            Text(
                text = stringResource(R.string.service_states_title),
                style = MaterialTheme.typography.headlineLarge,
                color = MaterialTheme.colorScheme.onBackground,
            )
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = stringResource(R.string.service_states_subtitle),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            Spacer(modifier = Modifier.height(32.dp))

            // ПУСТЫЕ СОСТОЯНИЯ
            Text(
                text = stringResource(R.string.service_states_empty_section),
                style = MaterialTheme.typography.bodySmall.copy(
                    fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
                ),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(modifier = Modifier.height(16.dp))

            Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                EmptyStateCard(
                    title = stringResource(R.string.empty_no_acts_title),
                    subtitle = "${stringResource(R.string.empty_no_acts_body1)}\n${stringResource(R.string.empty_no_acts_body2)}",
                    buttonText = stringResource(R.string.empty_to_properties),
                    onButtonClick = {},
                    icon = Icons.Rounded.Description,
                    modifier = Modifier.width(216.dp),
                )
                EmptyStateCard(
                    title = stringResource(R.string.empty_no_requests_title),
                    subtitle = "${stringResource(R.string.empty_no_requests_body1)}\n${stringResource(R.string.empty_no_requests_body2)}",
                    buttonText = stringResource(R.string.empty_report_problem),
                    onButtonClick = {},
                    icon = Icons.Rounded.Build,
                    buttonStyle = EmptyStateButtonStyle.PRIMARY,
                    modifier = Modifier.width(216.dp),
                )
                EmptyStateCard(
                    title = stringResource(R.string.empty_no_consultations_title),
                    subtitle = "${stringResource(R.string.empty_no_consultations_body1)}\n${stringResource(R.string.empty_no_consultations_body2)}",
                    buttonText = stringResource(R.string.empty_ask_ai),
                    onButtonClick = {},
                    icon = Icons.Rounded.AutoAwesome,
                    iconTintColor = AppTheme.extra.ai,
                    iconBgColor = AppTheme.extra.aiLight,
                    buttonStyle = EmptyStateButtonStyle.AI,
                    modifier = Modifier.width(216.dp),
                )
            }

            Spacer(modifier = Modifier.height(32.dp))

            // ЗАГРУЗКА
            Text(
                text = stringResource(R.string.service_states_loading_section),
                style = MaterialTheme.typography.bodySmall.copy(
                    fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
                ),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(modifier = Modifier.height(16.dp))

            Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                SkeletonListCard(modifier = Modifier.width(336.dp))

                Column(modifier = Modifier.width(328.dp)) {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = AppShapes.medium,
                        color = Palette.Background,
                    ) {
                        Row(
                            modifier = Modifier.padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(28.dp)
                                    .clip(RoundedCornerShape(14.dp))
                                    .background(AppTheme.extra.ai),
                                contentAlignment = Alignment.Center,
                            ) {
                                Icon(
                                    imageVector = Icons.Rounded.AutoAwesome,
                                    contentDescription = null,
                                    tint = Color.White,
                                    modifier = Modifier.size(16.dp),
                                )
                            }
                            Spacer(modifier = Modifier.width(12.dp))
                            Text(
                                text = stringResource(R.string.loading_looking_at_photo),
                                style = MaterialTheme.typography.titleMedium,
                                color = AppTheme.extra.ai,
                            )
                        }
                    }
                }
            }

            Spacer(modifier = Modifier.height(32.dp))

            // ОШИБКИ
            Text(
                text = stringResource(R.string.service_states_errors_section),
                style = MaterialTheme.typography.bodySmall.copy(
                    fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
                ),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(modifier = Modifier.height(16.dp))

            Column(
                verticalArrangement = Arrangement.spacedBy(12.dp),
                modifier = Modifier.width(400.dp),
            ) {
                OfflineBanner(
                    title = stringResource(R.string.error_no_network_title),
                    subtitle = stringResource(R.string.error_no_network_subtitle),
                )
                UploadErrorBanner(
                    title = stringResource(R.string.error_photo_failed_title),
                    subtitle = stringResource(R.string.error_photo_failed_subtitle),
                    actionText = stringResource(R.string.error_retry),
                    onActionClick = {},
                )
                AiUnavailableBanner(
                    title = stringResource(R.string.error_ai_unavailable_title),
                    body = "${stringResource(R.string.error_ai_unavailable_line1)}\n${stringResource(R.string.error_ai_unavailable_line2)}\n${stringResource(R.string.error_ai_unavailable_line3)}",
                )
            }

            Spacer(modifier = Modifier.height(32.dp))

            // ПОДТВЕРЖДЕНИЯ
            Text(
                text = stringResource(R.string.service_states_confirmations_section),
                style = MaterialTheme.typography.bodySmall.copy(
                    fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
                ),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(modifier = Modifier.height(16.dp))

            Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                ConfirmDialogCard(
                    title = stringResource(R.string.dialog_sign_act_title),
                    subtitle = "${stringResource(R.string.dialog_sign_act_line1)}\n${stringResource(R.string.dialog_sign_act_line2)}",
                    confirmText = stringResource(R.string.dialog_sign),
                    cancelText = stringResource(R.string.dialog_cancel),
                    onConfirm = {},
                    onCancel = {},
                    icon = Icons.Rounded.Shield,
                    iconTintColor = Palette.Primary,
                    iconBgColor = Palette.PrimaryLight,
                    buttonStyle = ConfirmButtonStyle.PRIMARY,
                )

                ConfirmDialogCard(
                    title = stringResource(R.string.dialog_delete_balcony_title),
                    subtitle = "${stringResource(R.string.dialog_delete_balcony_line1)}\n${stringResource(R.string.dialog_delete_balcony_line2)}",
                    confirmText = stringResource(R.string.dialog_delete),
                    cancelText = stringResource(R.string.dialog_cancel),
                    onConfirm = {},
                    onCancel = {},
                    icon = Icons.Rounded.Delete,
                    iconTintColor = Palette.Danger,
                    iconBgColor = Palette.DangerLight,
                    buttonStyle = ConfirmButtonStyle.DANGER,
                )

                ConfirmDialogCard(
                    title = stringResource(R.string.dialog_revoke_signature_title),
                    subtitle = "${stringResource(R.string.dialog_revoke_signature_line1)}\n${stringResource(R.string.dialog_revoke_signature_line2)}",
                    confirmText = stringResource(R.string.dialog_revoke),
                    cancelText = stringResource(R.string.dialog_cancel),
                    onConfirm = {},
                    onCancel = {},
                    icon = Icons.Rounded.Refresh,
                    iconTintColor = Palette.Warning,
                    iconBgColor = Palette.WarningLight,
                    buttonStyle = ConfirmButtonStyle.DARK,
                )
            }
        }
    }
}

@Preview(name = "00 · UI-кит", showBackground = true, widthDp = 760, heightDp = 844)
@Composable
fun UiKit00Preview() {
    FixsnapTheme {
        UiKitContent()
    }
}

@Preview(name = "n15k · Служебные состояния", showBackground = true, widthDp = 760, heightDp = 1300)
@Composable
fun ServiceStates15kPreview() {
    FixsnapTheme {
        ServiceStatesContent()
    }
}
