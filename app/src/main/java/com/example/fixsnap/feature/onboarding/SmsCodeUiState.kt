package com.example.fixsnap.feature.onboarding


data class SmsCodeUiState(
    val code: String,
    val recipient: String,
    val loading: Boolean = false,
    val error: String? = null,
    val resendAfterSeconds: Int? = null,
)

sealed interface SmsCodeAction {
    data object Back : SmsCodeAction
    data object EditPhone : SmsCodeAction
    data class Key(val digit: Char?) : SmsCodeAction
}
