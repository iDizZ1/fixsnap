package com.example.fixsnap.feature.onboarding

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AutoAwesome
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.CameraAlt
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Description
import androidx.compose.material.icons.rounded.Home
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.Person
import androidx.compose.material.icons.rounded.RadioButtonUnchecked
import androidx.compose.material.icons.rounded.Shield
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.ui.components.EntryPage
import com.example.fixsnap.ui.components.IconDisc
import com.example.fixsnap.ui.components.OnboardingBackdrop
import com.example.fixsnap.ui.components.PhotoPlaceholder
import com.example.fixsnap.ui.components.PrimaryButton
import com.example.fixsnap.ui.components.SignatureRow
import com.example.fixsnap.ui.components.StatusChip
import com.example.fixsnap.ui.components.StatusChipStyle
import com.example.fixsnap.ui.components.TimestampBadge
import com.example.fixsnap.ui.components.TwoToneTitle
import com.example.fixsnap.ui.theme.AppShapes
import com.example.fixsnap.ui.theme.AppTheme
import com.example.fixsnap.ui.theme.FixsnapTheme
import com.example.fixsnap.ui.theme.PillShape
import com.example.fixsnap.ui.theme.Spacing

@Composable
fun OnboardingScreen(state: OnboardingUiState, onAction: (OnboardingAction) -> Unit, modifier: Modifier = Modifier) {
    val page = state.slide
    EntryPage(modifier, footer = {
        Column(Modifier.fillMaxWidth().padding(horizontal = Spacing.X6, vertical = Spacing.X2), horizontalAlignment = Alignment.CenterHorizontally) {
            Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                IntroSlide.entries.forEach { slide ->
                    Spacer(Modifier.size(if (slide == page) Spacing.X6 else Spacing.X1 * 1.5f, Spacing.X1 * 1.5f)
                        .background(if (slide == page) MaterialTheme.colorScheme.primary else AppTheme.extra.line, PillShape))
                }
            }
            Spacer(Modifier.height(Spacing.X6))
            PrimaryButton(when (page) {
                IntroSlide.INVENTORY -> stringResource(R.string.onboarding_continue)
                IntroSlide.REPAIR -> stringResource(R.string.onboarding_next)
                IntroSlide.SIGNATURES -> stringResource(R.string.onboarding_start)
            }, { onAction(OnboardingAction.Continue) })
            Row(Modifier.clickable { onAction(OnboardingAction.Login) }.padding(Spacing.X4)) {
                Text(stringResource(R.string.onboarding_account), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
                Spacer(Modifier.width(Spacing.X1))
                Text(stringResource(R.string.onboarding_login), style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
            }
        }
    }) {
        OnboardingBackdrop {
            Column(Modifier.fillMaxWidth().padding(horizontal = Spacing.X6, vertical = Spacing.X4)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(Spacing.X5 * 2).background(MaterialTheme.colorScheme.primary, AppShapes.small), contentAlignment = Alignment.Center) {
                        Icon(Icons.Rounded.CameraAlt, null, tint = MaterialTheme.colorScheme.onPrimary)
                    }
                    Spacer(Modifier.width(Spacing.X2))
                    Text(stringResource(R.string.onboarding_brand), Modifier.weight(1f), style = MaterialTheme.typography.headlineMedium)
                    if (page != IntroSlide.INVENTORY) Text(stringResource(R.string.onboarding_skip), Modifier.clickable { onAction(OnboardingAction.Skip) }, style = MaterialTheme.typography.titleSmall, color = AppTheme.extra.muted)
                }
                Spacer(Modifier.height(Spacing.X5))
                SlideIllustration(page)
                Spacer(Modifier.height(Spacing.X3))
            }
        }
        Column(Modifier.fillMaxWidth().padding(Spacing.X6)) {
            when (page) {
                IntroSlide.INVENTORY -> {
                    TwoToneTitle(stringResource(R.string.onboarding_intro_title), stringResource(R.string.onboarding_intro_accent))
                    SlideDescription(stringResource(R.string.onboarding_intro_description))
                    Text(stringResource(R.string.onboarding_role_question), style = MaterialTheme.typography.titleSmall, color = AppTheme.extra.muted)
                    Spacer(Modifier.height(Spacing.X2))
                    Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X3)) {
                        Role.entries.forEach { role ->
                            val owner = role == Role.OWNER
                            val selected = state.role == role
                            val color = if (selected) MaterialTheme.colorScheme.primary else AppTheme.extra.line
                            Column(Modifier.weight(1f).clip(AppShapes.medium)
                                .background(if (selected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface)
                                .border(if (selected) Spacing.X1 / 2 else Spacing.X1 / 4, color, AppShapes.medium)
                                .clickable { onAction(OnboardingAction.SelectRole(role)) }.padding(Spacing.X4)) {
                                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                    Icon(if (owner) Icons.Rounded.Home else Icons.Rounded.Person, null, tint = if (selected) color else AppTheme.extra.muted)
                                    Icon(if (selected) Icons.Rounded.CheckCircle else Icons.Rounded.RadioButtonUnchecked, null, tint = color)
                                }
                                Spacer(Modifier.height(Spacing.X2))
                                Text(if (owner) stringResource(R.string.onboarding_owner) else stringResource(R.string.onboarding_tenant), style = MaterialTheme.typography.titleLarge)
                                Text(if (owner) stringResource(R.string.onboarding_owner_hint) else stringResource(R.string.onboarding_tenant_hint), style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
                            }
                        }
                    }
                }
                IntroSlide.REPAIR -> {
                    TwoToneTitle(stringResource(R.string.onboarding_repair_title), stringResource(R.string.onboarding_repair_accent))
                    SlideDescription(stringResource(R.string.onboarding_repair_description))
                    FeatureLine(Icons.Rounded.Build, stringResource(R.string.onboarding_repair_steps))
                    FeatureLine(Icons.Rounded.Warning, stringResource(R.string.onboarding_repair_safety))
                }
                IntroSlide.SIGNATURES -> {
                    TwoToneTitle(stringResource(R.string.onboarding_sign_title), stringResource(R.string.onboarding_sign_accent))
                    SlideDescription(stringResource(R.string.onboarding_sign_description))
                    FeatureLine(Icons.Rounded.Shield, stringResource(R.string.onboarding_sign_export))
                    FeatureLine(Icons.Rounded.Description, stringResource(R.string.onboarding_sign_pdf))
                }
            }
        }
    }
}

@Composable
private fun SlideDescription(text: String) {
    Spacer(Modifier.height(Spacing.X3))
    Text(text, style = MaterialTheme.typography.bodyLarge, color = AppTheme.extra.muted)
    Spacer(Modifier.height(Spacing.X6))
}

@Composable
private fun FeatureLine(icon: ImageVector, text: String) {
    Row(Modifier.padding(bottom = Spacing.X3), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(Spacing.X3)) {
        IconDisc(icon, Spacing.X8, MaterialTheme.colorScheme.primaryContainer, MaterialTheme.colorScheme.primary)
        Text(text, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
private fun SlideIllustration(page: IntroSlide) {
    val panel = Modifier.fillMaxWidth().aspectRatio(342f / 214f)
    if (page == IntroSlide.SIGNATURES) {
        Column(panel.background(MaterialTheme.colorScheme.surface, AppShapes.large).padding(Spacing.X4), verticalArrangement = Arrangement.SpaceEvenly) {
            SignatureRow(stringResource(R.string.uikit_owner_initials), stringResource(R.string.onboarding_owner_signed), stringResource(R.string.onboarding_owner_time), MaterialTheme.colorScheme.primary)
            HorizontalDivider(color = AppTheme.extra.fill)
            SignatureRow(stringResource(R.string.uikit_tenant_initials), stringResource(R.string.onboarding_tenant_signed), stringResource(R.string.onboarding_tenant_time), AppTheme.extra.ai)
            HorizontalDivider(color = AppTheme.extra.fill)
            Row(Modifier.fillMaxWidth().background(AppTheme.extra.successLight, AppShapes.small).padding(Spacing.X2), verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Rounded.Lock, null, Modifier.size(Spacing.X4), tint = AppTheme.extra.success)
                Spacer(Modifier.width(Spacing.X2))
                Text(stringResource(R.string.onboarding_hash), style = MaterialTheme.typography.labelMedium, color = AppTheme.extra.success)
            }
        }
    } else PhotoPlaceholder(panel, shape = AppShapes.large) {
        Box(Modifier.fillMaxSize().padding(Spacing.X3)) {
            if (page == IntroSlide.INVENTORY) {
                StatusChip(stringResource(R.string.uikit_ai_button), Modifier.align(Alignment.TopEnd), StatusChipStyle.AI, Icons.Rounded.AutoAwesome,
                    backgroundColor = AppTheme.extra.ai, textColor = MaterialTheme.colorScheme.onPrimary)
                StatusChip(stringResource(R.string.onboarding_sofa), Modifier.align(Alignment.CenterStart).offset(y = -Spacing.X8), backgroundColor = AppTheme.extra.detect, textColor = MaterialTheme.colorScheme.onSurface)
                TimestampBadge(stringResource(R.string.onboarding_stamp), Modifier.align(Alignment.BottomStart))
            } else {
                StatusChip(stringResource(R.string.onboarding_siphon), style = StatusChipStyle.AI, icon = Icons.Rounded.AutoAwesome,
                    backgroundColor = AppTheme.extra.ai, textColor = MaterialTheme.colorScheme.onPrimary)
                Column(Modifier.align(Alignment.BottomEnd).background(MaterialTheme.colorScheme.surface, AppShapes.medium).padding(Spacing.X3)) {
                    Text(stringResource(R.string.onboarding_repair_self), style = MaterialTheme.typography.titleSmall)
                    Text(stringResource(R.string.onboarding_repair_cost), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                    Spacer(Modifier.height(Spacing.X2))
                    HorizontalDivider(color = AppTheme.extra.fill)
                    Spacer(Modifier.height(Spacing.X2))
                    Row(horizontalArrangement = Arrangement.spacedBy(Spacing.X2)) {
                        Text(stringResource(R.string.onboarding_plumber), style = MaterialTheme.typography.titleSmall)
                        Text(stringResource(R.string.onboarding_plumber_cost), style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                    }
                }
            }
        }
    }
}

@Preview(name = "01", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun InventoryPreview() {
    FixsnapTheme { OnboardingScreen(OnboardingPreviewData.inventory, {}) }
}

@Preview(name = "n01b", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun RepairPreview() {
    FixsnapTheme { OnboardingScreen(OnboardingPreviewData.repair, {}) }
}

@Preview(name = "n01c", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun SignaturesPreview() {
    FixsnapTheme { OnboardingScreen(OnboardingPreviewData.signatures, {}) }
}

@Preview(name = "01 · Арендатор", showBackground = true, widthDp = 390, heightDp = 844)
@Composable
private fun TenantPreview() {
    FixsnapTheme { OnboardingScreen(OnboardingPreviewData.inventory.copy(role = Role.TENANT), {}) }
}
