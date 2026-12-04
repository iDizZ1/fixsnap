package com.example.fixsnap.feature.profile

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ExitToApp
import androidx.compose.material.icons.automirrored.rounded.KeyboardArrowRight
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material.icons.outlined.DeleteOutline
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.automirrored.outlined.HelpOutline
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.MailOutline
import androidx.compose.material.icons.outlined.NotificationsNone
import androidx.compose.material.icons.outlined.PersonOutline
import androidx.compose.material.icons.outlined.Phone
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.feature.profile.ProfileAction.Preference
import com.example.fixsnap.feature.profile.ProfileAction.Tap
import com.example.fixsnap.ui.components.AppBottomBar
import com.example.fixsnap.ui.components.Avatar
import com.example.fixsnap.ui.components.BottomTab
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun ProfileScreen(state: ProfileUiState, onAction: (ProfileAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Surface(modifier.fillMaxSize(), color = colors.background, contentColor = colors.onBackground) {
        Column {
            Column(
                Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = Dimens.ScreenPadding).padding(top = Spacing.X8 + Spacing.X2, bottom = Spacing.X5),
                verticalArrangement = Arrangement.spacedBy(Spacing.X4),
            ) {
                Text(stringResource(R.string.nav_profile), style = MaterialTheme.typography.headlineLarge)
                ProfileSummary(state) { onAction(Tap.EDIT_NAME) }
                Column(Modifier.padding(top = Spacing.X4), verticalArrangement = Arrangement.spacedBy(Spacing.X4)) {
                    ProfileSection(stringResource(R.string.profile_act_details)) {
                        ProfileLink(Icons.Outlined.PersonOutline, stringResource(R.string.profile_name), { onAction(Tap.EDIT_NAME) }, stringResource(R.string.profile_name_hint), state.name)
                        ProfileDivider()
                        ProfileLink(Icons.Outlined.Phone, stringResource(R.string.profile_phone), { onAction(Tap.EDIT_PHONE) }, stringResource(R.string.profile_phone_hint), state.phone)
                        ProfileDivider()
                        ProfileLink(Icons.Outlined.MailOutline, stringResource(R.string.profile_pdf_email), { onAction(Tap.EDIT_EMAIL) }, stringResource(R.string.profile_pdf_email_hint), state.email)
                    }
                    ProfileSection(stringResource(R.string.navigation_notifications)) {
                        ProfileToggle(Icons.Outlined.NotificationsNone, stringResource(R.string.profile_push), stringResource(R.string.profile_push_hint), state.pushEnabled) {
                            onAction(ProfileAction.Toggle(Preference.PUSH, it))
                        }
                        ProfileDivider()
                        ProfileToggle(Icons.Outlined.ChatBubbleOutline, stringResource(R.string.profile_sms), stringResource(R.string.profile_sms_hint), true)
                        ProfileDivider()
                        ProfileToggle(Icons.Outlined.MailOutline, stringResource(R.string.profile_email), stringResource(R.string.profile_email_hint), state.emailEnabled) {
                            onAction(ProfileAction.Toggle(Preference.EMAIL, it))
                        }
                    }
                    ProfileSection(stringResource(R.string.profile_camera)) {
                        ProfileToggle(Icons.Outlined.LocationOn, stringResource(R.string.profile_geotag), stringResource(R.string.profile_geotag_hint), state.geotagEnabled) {
                            onAction(ProfileAction.Toggle(Preference.GEOTAG, it))
                        }
                    }
                    ProfileSection(stringResource(R.string.profile_more)) {
                        ProfileLink(Icons.AutoMirrored.Outlined.HelpOutline, stringResource(R.string.profile_help), { onAction(Tap.HELP) })
                        ProfileDivider()
                        ProfileLink(Icons.AutoMirrored.Outlined.ExitToApp, stringResource(R.string.profile_sign_out), { onAction(Tap.SIGN_OUT) })
                    }
                }
                Surface(color = colors.surface, shape = MaterialTheme.shapes.large) {
                    ProfileLink(Icons.Outlined.DeleteOutline, stringResource(R.string.profile_delete), { onAction(Tap.DELETE_ACCOUNT) }, destructive = true)
                }
                Text(stringResource(R.string.profile_delete_hint), style = AppText.Text13, color = AppTheme.extra.muted)
            }
            AppBottomBar(BottomTab.PROFILE, { onAction(ProfileAction.Tab(it)) }, { onAction(Tap.CAMERA) })
        }
    }
}

@Composable
private fun ProfileSummary(state: ProfileUiState, onEdit: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Surface(color = colors.surface, shape = MaterialTheme.shapes.large) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = Spacing.X3 + Spacing.X1 / 2, vertical = Spacing.X4),
            horizontalArrangement = Arrangement.spacedBy(Spacing.X3), verticalAlignment = Alignment.CenterVertically,
        ) {
            val typography = MaterialTheme.typography
            MaterialTheme(typography = typography.copy(labelMedium = typography.titleLarge)) {
                Avatar(state.initials, size = Dimens.ButtonHeight + Spacing.X1)
            }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
                Text(state.name, style = MaterialTheme.typography.titleLarge)
                Text(
                    stringResource(R.string.profile_role_counts, state.ownedCount, state.rentedCount),
                    style = AppText.Text13, color = AppTheme.extra.muted,
                )
            }
            Surface(onClick = onEdit, color = colors.background, shape = CircleShape) {
                Box(Modifier.size(Spacing.X8 + Spacing.X1), contentAlignment = Alignment.Center) {
                    Icon(Icons.Outlined.Edit, stringResource(R.string.profile_name), Modifier.size(Spacing.X4))
                }
            }
        }
    }
}

@Composable
private fun ProfileSection(title: String, content: @Composable ColumnScope.() -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
        Text(title, style = AppText.Text13Strong, color = AppTheme.extra.muted)
        Surface(color = MaterialTheme.colorScheme.surface, shape = MaterialTheme.shapes.large) {
            Column(content = content)
        }
    }
}

@Composable
private fun ProfileDivider() {
    HorizontalDivider(
        Modifier.padding(start = Spacing.X8 + Spacing.X3, end = Spacing.X4),
        color = MaterialTheme.colorScheme.surfaceVariant,
    )
}

@Composable
private fun ProfileLink(
    icon: ImageVector,
    title: String,
    onClick: () -> Unit,
    detail: String? = null,
    value: String? = null,
    destructive: Boolean = false,
) {
    val colors = MaterialTheme.colorScheme
    Surface(onClick = onClick, color = colors.surface) {
        ProfileRow(icon, title, detail, value, if (destructive) colors.error else colors.onSurface) {
            if (!destructive) Icon(Icons.AutoMirrored.Rounded.KeyboardArrowRight, null, Modifier.size(Spacing.X4), tint = AppTheme.extra.subtle)
        }
    }
}

@Composable
private fun ProfileToggle(
    icon: ImageVector,
    title: String,
    detail: String,
    checked: Boolean,
    onToggle: ((Boolean) -> Unit)? = null,
) {
    val colors = MaterialTheme.colorScheme
    ProfileRow(icon, title, detail, value = null, color = colors.onSurface) {
        Switch(
            checked, onToggle, enabled = onToggle != null,
            colors = SwitchDefaults.colors(
                uncheckedTrackColor = colors.outline, uncheckedBorderColor = colors.outline, uncheckedThumbColor = colors.surface,
                disabledCheckedTrackColor = colors.primary, disabledCheckedThumbColor = colors.onPrimary,
            ),
        )
    }
}

@Composable
private fun ProfileRow(
    icon: ImageVector,
    title: String,
    detail: String?,
    value: String?,
    color: Color,
    trailing: @Composable () -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    Row(
        Modifier.fillMaxWidth().heightIn(min = if (detail == null) Spacing.X8 + Spacing.X5 else Spacing.X8 + Spacing.X6 + Spacing.X1)
            .padding(horizontal = Spacing.X4, vertical = Spacing.X1),
        horizontalArrangement = Arrangement.spacedBy(Spacing.X3),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, null, Modifier.size(Spacing.X4), tint = if (color == colors.error) color else AppTheme.extra.muted)
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
            if (value == null) {
                Text(title, style = MaterialTheme.typography.titleMedium, color = color)
            } else {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Text(title, style = MaterialTheme.typography.titleMedium, color = color)
                    Text(value, style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
                }
            }
            if (detail != null) Text(detail, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
        trailing()
    }
}

@Preview(name = "n13", showBackground = true, widthDp = 390, heightDp = 1090)
@Composable
private fun ProfilePreview() {
    FixsnapTheme { ProfileScreen(ProfilePreviewData.Sample, {}) }
}
