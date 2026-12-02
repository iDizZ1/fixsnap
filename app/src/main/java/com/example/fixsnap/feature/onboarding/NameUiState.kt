package com.example.fixsnap.feature.onboarding

import com.example.fixsnap.domain.model.Role

data class NameUiState(
    val firstName: String,
    val lastName: String,
    val role: Role = Role.OWNER,
)

sealed interface NameAction {
    data object Back : NameAction
    data object Continue : NameAction
    data class FirstName(val value: String) : NameAction
    data class LastName(val value: String) : NameAction
}
