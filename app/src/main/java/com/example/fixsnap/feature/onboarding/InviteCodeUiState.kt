package com.example.fixsnap.feature.onboarding


data class InviteCodeUiState(
    val expiredCode: String,
)

sealed interface InviteCodeAction {
    data object Back : InviteCodeAction
    data object RequestNew : InviteCodeAction
    data object EnterOther : InviteCodeAction
}
