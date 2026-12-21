package com.example.fixsnap.feature.onboarding


data class PhoneLoginUiState(
    val phone: String,
    val consent: Boolean,
    val loading: Boolean = false,
    val error: String? = null,
)

sealed interface PhoneLoginAction {
    data object Back : PhoneLoginAction
    data object ToggleConsent : PhoneLoginAction
    data class Key(val digit: Char?) : PhoneLoginAction
    data object GetCode : PhoneLoginAction
}
