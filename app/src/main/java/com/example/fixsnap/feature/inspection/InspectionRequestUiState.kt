package com.example.fixsnap.feature.inspection

import androidx.annotation.StringRes

data class InspectionRequestUiState(
    @param:StringRes val address: Int,
    val rooms: List<InspectionRequestRoom>,
    val selectedRooms: Set<Int>,
    val deadlines: List<InspectionDeadline>,
    val selectedDeadline: Int,
    val comment: String,
)

data class InspectionRequestRoom(@param:StringRes val name: Int, val angles: Int)

data class InspectionDeadline(@param:StringRes val label: Int, val date: String)

sealed interface InspectionRequestAction {
    data object Back : InspectionRequestAction
    data object SelectAll : InspectionRequestAction
    data object Send : InspectionRequestAction
    data class ToggleRoom(@param:StringRes val room: Int) : InspectionRequestAction
    data class SelectDeadline(val option: Int) : InspectionRequestAction
    data class EditComment(val text: String) : InspectionRequestAction
}
