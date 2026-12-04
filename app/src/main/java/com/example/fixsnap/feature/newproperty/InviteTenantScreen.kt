package com.example.fixsnap.feature.newproperty

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AccessTime
import androidx.compose.material.icons.outlined.CameraAlt
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.IosShare
import androidx.compose.material.icons.outlined.Link
import androidx.compose.material.icons.outlined.PersonAddAlt
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.NewPropertyHeading
import com.example.fixsnap.ui.components.NewPropertyWizard
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.theme.AppText
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.ButtonShape
import com.example.fixsnap.ui.theme.Dimens
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun InviteTenantScreen(state: InviteTenantUiState, onAction: (InviteTenantAction) -> Unit, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    NewPropertyWizard(
        4, { onAction(InviteTenantAction.CLOSE) }, modifier,
        footer = {
            PrimaryButton(
                stringResource(R.string.newproperty_start_inventory), { onAction(InviteTenantAction.START_INVENTORY) },
                height = Dimens.ButtonHeight + Spacing.X1, icon = Icons.Outlined.CameraAlt,
                containerColor = colors.onSurface, contentColor = colors.onPrimary,
            )
        },
    ) {
        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(Spacing.X2)) {
            IconDisc(Icons.Outlined.PersonAddAlt, Spacing.X8 * 2 + Spacing.X2, colors.primaryContainer, colors.primary)
            NewPropertyHeading(
                stringResource(R.string.newproperty_invite_heading),
                stringResource(R.string.newproperty_invite_hint), centered = true,
            )
        }
        Spacer(Modifier.height(Spacing.X6))
        InvitationCode(state) { onAction(InviteTenantAction.COPY) }
        Spacer(Modifier.height(Spacing.X3))
        Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
            StatusChip(
                stringResource(R.string.newproperty_invite_expiry, state.expiresAt),
                style = StatusChipStyle.WORN, icon = Icons.Outlined.AccessTime,
            )
        }
        Spacer(Modifier.height(Spacing.X3))
        InvitationActions(onShare = { onAction(InviteTenantAction.SHARE) }, onCopy = { onAction(InviteTenantAction.COPY) })
        Spacer(Modifier.height(Spacing.X4))
        TenantPending { onAction(InviteTenantAction.RESEND) }
        Spacer(Modifier.height(Spacing.X3))
        Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
            Text(stringResource(R.string.newproperty_resend_hint), style = AppText.Text13, color = AppTheme.extra.muted)
        }
    }
}

@Composable
private fun InvitationCode(state: InviteTenantUiState, onCopy: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Surface(Modifier.fillMaxWidth(), color = colors.surface, shape = MaterialTheme.shapes.large) {
        Column(
            Modifier.padding(Spacing.X4),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(Spacing.X3),
        ) {
            Text(stringResource(R.string.onboarding_invite_title), style = AppText.Text13Strong, color = AppTheme.extra.muted)
            Row(Modifier.fillMaxWidth()) {
                state.code.forEachIndexed { index, digit ->
                    if (index > 0) Spacer(Modifier.width(if (index == 3) Spacing.X5 else Spacing.X2))
                    Surface(
                        Modifier.weight(1f).height(Dimens.ButtonHeightLarge + Spacing.X1 / 2),
                        color = colors.background, shape = MaterialTheme.shapes.small,
                        border = BorderStroke(Spacing.X1 / 4, colors.outline),
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Text(digit.toString(), style = MaterialTheme.typography.headlineLarge)
                        }
                    }
                }
            }
            Surface(
                onClick = onCopy, modifier = Modifier.fillMaxWidth().padding(horizontal = Spacing.X2),
                color = colors.background, shape = MaterialTheme.shapes.extraSmall,
            ) {
                Row(
                    Modifier.padding(horizontal = Spacing.X3, vertical = Spacing.X2),
                    verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2),
                ) {
                    Icon(Icons.Outlined.Link, null, Modifier.size(Spacing.X4), tint = AppTheme.extra.muted)
                    Text(state.link, Modifier.weight(1f), style = MaterialTheme.typography.titleSmall)
                    Icon(Icons.Outlined.ContentCopy, stringResource(R.string.newproperty_copy), Modifier.size(Spacing.X4), tint = colors.primary)
                }
            }
        }
    }
}

@Composable
private fun InvitationActions(onShare: () -> Unit, onCopy: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val padding = PaddingValues(horizontal = Spacing.X2, vertical = Spacing.X2)
    Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X4)) {
        Button(
            onShare, Modifier.weight(1f).heightIn(min = Dimens.ButtonHeight + Spacing.X1),
            shape = ButtonShape, contentPadding = padding,
        ) {
            InvitationActionLabel(stringResource(R.string.property_share), Icons.Outlined.IosShare)
        }
        OutlinedButton(
            onCopy, Modifier.weight(1f).heightIn(min = Dimens.ButtonHeight + Spacing.X1),
            shape = ButtonShape, contentPadding = padding,
            border = BorderStroke(Spacing.X1 / 3, colors.outline),
            colors = ButtonDefaults.outlinedButtonColors(containerColor = colors.surface, contentColor = colors.onSurface),
        ) {
            InvitationActionLabel(stringResource(R.string.newproperty_copy), Icons.Outlined.ContentCopy)
        }
    }
}

@Composable
private fun InvitationActionLabel(label: String, icon: ImageVector) {
    Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, Modifier.size(Spacing.X5))
        Text(label, style = MaterialTheme.typography.labelLarge)
    }
}

@Composable
private fun TenantPending(onResend: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    Surface(Modifier.fillMaxWidth(), color = colors.surface, shape = MaterialTheme.shapes.medium) {
        Column(Modifier.padding(horizontal = Spacing.X4, vertical = Spacing.X2), verticalArrangement = Arrangement.spacedBy(Spacing.X1)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                Box(Modifier.size(Spacing.X3).background(AppTheme.extra.warning, CircleShape))
                Text(stringResource(R.string.newproperty_waiting), Modifier.weight(1f), style = MaterialTheme.typography.titleMedium)
                TextButton(onClick = onResend, contentPadding = PaddingValues(horizontal = Spacing.X1)) {
                    Text(stringResource(R.string.newproperty_resend), style = AppText.Text13Strong)
                }
            }
            Text(
                stringResource(R.string.newproperty_waiting_hint), Modifier.padding(bottom = Spacing.X2),
                style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted,
            )
        }
    }
}

@Preview(name = "n11d", showBackground = true, widthDp = 390, heightDp = 784)
@Composable
private fun InviteTenantPreview() {
    FixsnapTheme { InviteTenantScreen(InviteTenantPreviewData.Invitation, {}) }
}
