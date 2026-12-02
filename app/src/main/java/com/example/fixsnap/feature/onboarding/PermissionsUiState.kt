package com.example.fixsnap.feature.onboarding


data class PermissionsUiState(
    val cameraDescription: String,
    val locationDescription: String,
)

sealed interface PermissionsAction {
    data object Allow : PermissionsAction
    data object Later : PermissionsAction
}
