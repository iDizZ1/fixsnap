package com.example.fixsnap.feature.newproperty

internal object NewPropertyAddressPreviewData {
    val Address = NewPropertyAddressUiState(
        address = "пр. Мира, 7, кв. 118",
        city = "Москва",
        area = "61",
        apartmentRooms = 2,
        suggestions = listOf(
            AddressSuggestion("пр. Мира, 7", "пр. Мира, 7, кв. 118", "Москва, Мещанский район", "Москва"),
            AddressSuggestion("пр. Мира, 71", "пр. Мира, 71", city = "Москва"),
        ),
    )
}
