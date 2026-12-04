package com.example.fixsnap.feature.inspection

import androidx.annotation.StringRes

data class InspectionTaskUiState(
    @param:StringRes val address: Int,
    @param:StringRes val ownerInitials: Int,
    val comment: String?,
    val dueDate: String,
    @param:StringRes val daysLeft: Int,
    val referenceDate: String,
    val captureTime: String,
    val rooms: List<InspectionTaskRoom>,
    @param:StringRes val expandedRoom: Int?,
)

data class InspectionTaskRoom(
    @param:StringRes val name: Int,
    val angleCount: Int,
    val captured: Int,
    val angles: List<InspectionAngle> = emptyList(),
)

data class InspectionAngle(
    @param:StringRes val title: Int,
    val capturedAt: String? = null,
    val next: Boolean = false,
)

sealed interface InspectionTaskAction {
    data object Back : InspectionTaskAction
    data object ContinueCapture : InspectionTaskAction
    data object Send : InspectionTaskAction
    data class ToggleRoom(@param:StringRes val room: Int) : InspectionTaskAction
    data class CaptureAngle(val angle: InspectionAngle) : InspectionTaskAction
}
