package com.example.fixsnap.feature.onboarding

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.LocationOn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.EntryPage
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.OnboardingBackdrop
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.TwoToneTitle
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun PermissionsScreen(state: PermissionsUiState, onAction: (PermissionsAction) -> Unit, modifier: Modifier = Modifier) {
    EntryPage(modifier, footer = {
        Column(Modifier.fillMaxWidth().padding(horizontal = Dimens.ScreenPadding), horizontalAlignment = Alignment.CenterHorizontally) {
            PrimaryButton(stringResource(R.string.onboarding_allow), { onAction(PermissionsAction.Allow) })
            Text(stringResource(R.string.onboarding_later), Modifier.clickable { onAction(PermissionsAction.Later) }.padding(Spacing.X4), style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
        }
    }) {
        OnboardingBackdrop {
            Row(Modifier.fillMaxWidth().aspectRatio(390f / 286f), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                IconDisc(Icons.Rounded.CameraAlt, Spacing.X8 * 3, MaterialTheme.colorScheme.primary, MaterialTheme.colorScheme.onPrimary)
                Spacer(Modifier.width(Spacing.X3))
                Box(Modifier.offset(y = Spacing.X6)) {
                    IconDisc(Icons.Rounded.LocationOn, Spacing.X6 * 3, AppTheme.extra.ai, MaterialTheme.colorScheme.onPrimary)
                }
            }
        }
        Column(Modifier.fillMaxWidth().padding(horizontal = Dimens.ScreenPadding, vertical = Spacing.X8)) {
            TwoToneTitle(stringResource(R.string.onboarding_permission_title), stringResource(R.string.onboarding_permission_accent))
            Spacer(Modifier.height(Spacing.X8))
            PermissionRow(Icons.Rounded.CameraAlt, stringResource(R.string.onboarding_camera), state.cameraDescription)
            Spacer(Modifier.height(Spacing.X6))
            PermissionRow(Icons.Rounded.LocationOn, stringResource(R.string.onboarding_location), state.locationDescription)
            Spacer(Modifier.height(Spacing.X6))
            Text(stringResource(R.string.onboarding_permission_note), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
    }
}

@Composable
private fun PermissionRow(icon: ImageVector, title: String, detail: String) {
    Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X3)) {
        IconDisc(icon, Spacing.X5 * 2, MaterialTheme.colorScheme.primaryContainer, MaterialTheme.colorScheme.primary)
        Column {
            Text(title, style = MaterialTheme.typography.titleMedium)
            Text(detail, style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
        }
    }
}

@Preview(name = "n01h", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun PermissionsPreview() {
    FixsnapTheme { PermissionsScreen(PermissionsPreviewData.sample(), {}) }
}
