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
import androidx.compose.material.icons.rounded.AccessTime
import androidx.compose.material.icons.automirrored.rounded.MenuBook
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material.icons.rounded.WaterDrop
import androidx.compose.material.icons.rounded.Upload
import androidx.compose.material.icons.rounded.Download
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
            .background(MaterialTheme.colorScheme.surface),
        color = MaterialTheme.colorScheme.surface,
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
                ColorSwatch(stringResource(R.string.uikit_color_primary), Palette.Primary, stringResource(R.string.uikit_hex_primary))
                ColorSwatch(stringResource(R.string.uikit_color_primarylight), Palette.PrimaryLight, stringResource(R.string.uikit_hex_primarylight))
                ColorSwatch(stringResource(R.string.uikit_color_ai), Palette.Ai, stringResource(R.string.uikit_hex_ai))
                ColorSwatch(stringResource(R.string.uikit_color_ailight), Palette.AiLight, stringResource(R.string.uikit_hex_ailight))
                ColorSwatch(stringResource(R.string.uikit_color_ink), Palette.Ink, stringResource(R.string.uikit_hex_ink))
                ColorSwatch(stringResource(R.string.uikit_color_muted), Palette.Muted, stringResource(R.string.uikit_hex_muted))
                ColorSwatch(stringResource(R.string.uikit_color_success), Palette.Success, stringResource(R.string.uikit_hex_success))
                ColorSwatch(stringResource(R.string.uikit_color_warning), Palette.Warning, stringResource(R.string.uikit_hex_warning))
                ColorSwatch(stringResource(R.string.uikit_color_danger), Palette.Danger, stringResource(R.string.uikit_hex_danger))
                ColorSwatch(stringResource(R.string.uikit_color_background), Palette.Background, stringResource(R.string.uikit_hex_background))
                ColorSwatch(stringResource(R.string.uikit_color_line), Palette.Line, stringResource(R.string.uikit_hex_line))
                ColorSwatch(stringResource(R.string.uikit_color_detect), Palette.Detect, stringResource(R.string.uikit_hex_detect))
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
                    Text(stringResource(R.string.uikit_type_h1), style = MaterialTheme.typography.headlineLarge)
                    Spacer(modifier = Modifier.height(12.dp))
                    Text(stringResource(R.string.uikit_type_h2), style = MaterialTheme.typography.headlineMedium)
                    Spacer(modifier = Modifier.height(12.dp))
                    Text(stringResource(R.string.uikit_type_h3), style = MaterialTheme.typography.titleLarge)
                    Spacer(modifier = Modifier.height(12.dp))
                    Text(stringResource(R.string.uikit_type_body), style = MaterialTheme.typography.bodyLarge)
                    Spacer(modifier = Modifier.height(12.dp))
                    Text(stringResource(R.string.uikit_type_caption), style = MaterialTheme.typography.bodySmall)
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
                        Avatar(initials = stringResource(R.string.uikit_owner_initials), backgroundColor = Palette.Primary)
                        Spacer(modifier = Modifier.width(8.dp))
                        Avatar(initials = stringResource(R.string.uikit_tenant_initials), backgroundColor = Palette.Ai)
                        Spacer(modifier = Modifier.width(16.dp))
                        TimestampBadge(timestamp = stringResource(R.string.uikit_timestamp))
                    }
                }
            }
            Spacer(Modifier.height(Spacing.X8))
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X6)) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                    Text(stringResource(R.string.uikit_section_grid), style = MaterialTheme.typography.labelMedium)
                    Text(stringResource(R.string.uikit_grid_frame), style = MaterialTheme.typography.bodyMedium)
                    Text(stringResource(R.string.uikit_grid_spacing), style = MaterialTheme.typography.bodyMedium)
                    Text(stringResource(R.string.uikit_grid_controls), style = MaterialTheme.typography.bodyMedium)
                }
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                    Text(stringResource(R.string.uikit_section_icons), style = MaterialTheme.typography.labelMedium)
                    val icons = listOf(
                        Icons.Rounded.CameraAlt,
                        Icons.Rounded.Home,
                        Icons.Rounded.Description,
                        Icons.Rounded.Person,
                        Icons.Rounded.AutoAwesome,
                        Icons.Rounded.AccessTime,
                        Icons.Rounded.LocationOn,
                        Icons.Rounded.Build,
                        Icons.AutoMirrored.Rounded.MenuBook,
                        Icons.Rounded.Notifications,
                        Icons.Rounded.Lock,
                        Icons.Rounded.Edit,
                        Icons.Rounded.Shield,
                        Icons.Rounded.WaterDrop,
                        Icons.Rounded.Warning,
                        Icons.Rounded.Image,
                        Icons.Rounded.Upload,
                        Icons.Rounded.Download,
                    )
                    icons.chunked(9).forEach { row ->
                        Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X3)) {
                            row.forEach { Icon(it, contentDescription = null, modifier = Modifier.size(Spacing.X5)) }
                        }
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
                .size(width = 103.dp, height = 56.dp)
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
            .background(MaterialTheme.colorScheme.surface),
        color = MaterialTheme.colorScheme.surface,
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

                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X3)) {
                    Surface(shape = AppShapes.medium, color = Palette.Background) {
                        Column(Modifier.fillMaxWidth().padding(Spacing.X4), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(Icons.Rounded.AutoAwesome, null, tint = Palette.Ai)
                                Spacer(Modifier.width(Spacing.X2))
                                Text(stringResource(R.string.loading_looking_at_photo), style = MaterialTheme.typography.titleMedium, color = Palette.Ai)
                            }
                            SkeletonBox(Modifier.fillMaxWidth(.8f).height(Spacing.X2))
                            SkeletonBox(Modifier.fillMaxWidth(.6f).height(Spacing.X2))
                        }
                    }
                    Surface(shape = AppShapes.medium, color = Palette.Background) {
                        Column(Modifier.fillMaxWidth().padding(Spacing.X4), verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                            Text(stringResource(R.string.loading_room_comparison), style = MaterialTheme.typography.titleSmall)
                            RoomProgress(stringResource(R.string.loading_living_room), 1f, Palette.Success)
                            RoomProgress(stringResource(R.string.loading_kitchen), .6f, Palette.Ai)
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

            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X4)) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X3)) {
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
                    Text(stringResource(R.string.error_invite_expired_title), style = MaterialTheme.typography.bodySmall)
                    ExpiredInviteNotice(onRequest = {})
                }
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X3)) {
                    AiUnavailableBanner(
                        title = stringResource(R.string.error_ai_unavailable_title),
                        body = "${stringResource(R.string.error_ai_unavailable_line1)}\n${stringResource(R.string.error_ai_unavailable_line2)}\n${stringResource(R.string.error_ai_unavailable_line3)}",
                    )
                    Text(stringResource(R.string.error_invalid_sms_code), style = MaterialTheme.typography.bodySmall)
                    InvalidSmsCode(code = stringResource(R.string.service_states_example_sms))
                }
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

@Composable
private fun RoomProgress(name: String, fraction: Float, color: Color) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(name, Modifier.width(84.dp), style = MaterialTheme.typography.bodySmall)
        Box(Modifier.fillMaxWidth().height(6.dp).clip(com.example.fixsnap.ui.theme.PillShape).background(Palette.Line)) {
            Spacer(Modifier.fillMaxWidth(fraction).height(6.dp).background(color))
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
