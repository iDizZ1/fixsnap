package com.example.fixsnap.feature.newproperty

import androidx.annotation.StringRes

data class NewPropertyRoomsUiState(
    val apartmentRooms: Int,
    val rooms: List<NewPropertyRoom>,
    val editingRoom: Int? = null,
)

data class NewPropertyRoom(
    val id: Int,
    @param:StringRes val label: Int? = null,
    val number: Int? = null,
    val customName: String? = null,
    val selected: Boolean = true,
)

sealed interface NewPropertyRoomsAction {
    data object Close : NewPropertyRoomsAction
    data object Add : NewPropertyRoomsAction
    data object DoneEditing : NewPropertyRoomsAction
    data object Next : NewPropertyRoomsAction
    data class Toggle(val id: Int) : NewPropertyRoomsAction
    data class Edit(val id: Int) : NewPropertyRoomsAction
    data class Rename(val id: Int, val name: String) : NewPropertyRoomsAction
}
