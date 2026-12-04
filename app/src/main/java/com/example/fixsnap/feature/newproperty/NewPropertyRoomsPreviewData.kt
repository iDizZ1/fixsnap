package com.example.fixsnap.feature.newproperty

import com.example.fixsnap.R

internal object NewPropertyRoomsPreviewData {
    val Rooms = template(apartmentRooms = 2)

    fun template(apartmentRooms: Int): NewPropertyRoomsUiState {
        val rooms = listOf(
            NewPropertyRoom(0, R.string.property_room_entry),
            NewPropertyRoom(1, R.string.property_room_kitchen),
            NewPropertyRoom(2, R.string.property_room_bath),
            NewPropertyRoom(3, R.string.newproperty_toilet, selected = false),
        ) + List(apartmentRooms) { index ->
            val label = when (index) {
                0 -> R.string.property_room_living
                1 -> R.string.property_room_bedroom
                else -> null
            }
            NewPropertyRoom(index + 4, label, number = index + 1)
        } + NewPropertyRoom(apartmentRooms + 4, R.string.property_room_balcony)
        return NewPropertyRoomsUiState(apartmentRooms, rooms)
    }
}
