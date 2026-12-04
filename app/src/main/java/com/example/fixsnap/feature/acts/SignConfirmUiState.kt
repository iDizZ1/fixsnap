package com.example.fixsnap.feature.acts

sealed interface SignConfirmUiState {
    data class Confirmation(val act: ActUiState, val amounts: ActAmounts?) : SignConfirmUiState

    data class Code(
        val amounts: ActAmounts?,
        val maskedPhone: String,
        val digits: String,
        val attemptsLeft: Int,
        val resendTime: String,
        val accepted: Boolean,
        val invalid: Boolean,
    ) : SignConfirmUiState
}

sealed interface SignConfirmAction {
    data object Back : SignConfirmAction
    data object RequestCode : SignConfirmAction
    data object ToggleAccepted : SignConfirmAction
    data class Key(val digit: Char?) : SignConfirmAction
}
