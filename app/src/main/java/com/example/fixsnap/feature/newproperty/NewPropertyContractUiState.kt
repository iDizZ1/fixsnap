package com.example.fixsnap.feature.newproperty

data class NewPropertyContractUiState(
    val checkIn: String,
    val checkOut: String,
    val deposit: String,
    val inspectionStart: String?,
    val fillLater: Boolean = false,
)

sealed interface NewPropertyContractAction {
    data object Close : NewPropertyContractAction
    data object Create : NewPropertyContractAction
    data class CheckIn(val text: String) : NewPropertyContractAction
    data class CheckOut(val text: String) : NewPropertyContractAction
    data class Deposit(val text: String) : NewPropertyContractAction
    data class FillLater(val enabled: Boolean) : NewPropertyContractAction
}
