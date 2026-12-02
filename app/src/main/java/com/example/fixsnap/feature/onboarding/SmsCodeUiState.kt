package com.example.fixsnap.feature.onboarding


data class SmsCodeUiState(
    val code: String,
    val recipient: String,
)

sealed interface SmsCodeAction {
    data object Back : SmsCodeAction
    data object EditPhone : SmsCodeAction
    data class Key(val digit: Char?) : SmsCodeAction
}
