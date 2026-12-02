package com.example.fixsnap.feature.onboarding

import com.example.fixsnap.domain.model.Role

enum class IntroSlide { INVENTORY, REPAIR, SIGNATURES }

data class OnboardingUiState(
    val slide: IntroSlide,
    val role: Role = Role.OWNER,
)

sealed interface OnboardingAction {
    data class SelectRole(val role: Role) : OnboardingAction
    data object Continue : OnboardingAction
    data object Login : OnboardingAction
    data object Skip : OnboardingAction
}
