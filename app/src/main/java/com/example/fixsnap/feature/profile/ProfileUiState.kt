package com.example.fixsnap.feature.profile

import com.example.fixsnap.ui.components.BottomTab

data class ProfileUiState(
    val initials: String,
    val name: String,
    val phone: String,
    val email: String,
    val ownedCount: Int,
    val rentedCount: Int,
    val pushEnabled: Boolean,
    val emailEnabled: Boolean,
    val geotagEnabled: Boolean,
)

sealed interface ProfileAction {
    enum class Tap : ProfileAction { EDIT_NAME, EDIT_PHONE, EDIT_EMAIL, HELP, SIGN_OUT, DELETE_ACCOUNT, CAMERA }
    enum class Preference { PUSH, EMAIL, GEOTAG }
    data class Toggle(val preference: Preference, val enabled: Boolean) : ProfileAction
    data class Tab(val tab: BottomTab) : ProfileAction
}
