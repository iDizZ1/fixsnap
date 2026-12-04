package com.example.fixsnap.feature.newproperty

data class NewPropertyAddressUiState(
    val address: String,
    val city: String,
    val area: String,
    val apartmentRooms: Int,
    val suggestions: List<AddressSuggestion>,
    val showSuggestions: Boolean = true,
)

data class AddressSuggestion(val title: String, val address: String, val detail: String? = null, val city: String? = null)

sealed interface NewPropertyAddressAction {
    data object Close : NewPropertyAddressAction
    data object AddCover : NewPropertyAddressAction
    data object Next : NewPropertyAddressAction
    data class Address(val value: String) : NewPropertyAddressAction
    data class City(val value: String) : NewPropertyAddressAction
    data class Area(val value: String) : NewPropertyAddressAction
    data class Rooms(val delta: Int) : NewPropertyAddressAction
    data class Pick(val suggestion: AddressSuggestion) : NewPropertyAddressAction
}
