package com.example.fixsnap.feature.onboarding


data class InviteCodeUiState(
    val code: String,
    val expired: Boolean = true,
    val invalid: Boolean = false,
    val requested: Boolean = false,
)

sealed interface InviteCodeAction {
    data class Key(val digit: Char?) : InviteCodeAction
    data object Back : InviteCodeAction
    data object RequestNew : InviteCodeAction
    data object EnterOther : InviteCodeAction
}
