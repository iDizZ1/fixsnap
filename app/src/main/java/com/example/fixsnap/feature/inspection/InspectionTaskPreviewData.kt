package com.example.fixsnap.feature.inspection

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.example.fixsnap.R
import com.example.fixsnap.feature.compare.ComparePreviewData

object InspectionTaskPreviewData {
    @Composable
    fun task() = InspectionTaskUiState(
        address = R.string.properties_forest,
        ownerInitials = R.string.uikit_owner_initials,
        comment = stringResource(R.string.inspection_task_comment),
        dueDate = "27.10",
        daysLeft = R.string.inspection_days_seven,
        captureTime = "20.10, 13:24",
        referenceDate = ComparePreviewData.Before,
        rooms = listOf(
            InspectionTaskRoom(R.string.property_room_living, angleCount = 6, captured = 6),
            InspectionTaskRoom(
                R.string.property_room_kitchen, angleCount = 5, captured = 2,
                angles = listOf(
                    InspectionAngle(R.string.inspection_angle_overview, capturedAt = "20.10, 13:12"),
                    InspectionAngle(R.string.inspection_angle_window, capturedAt = "20.10, 13:12"),
                    InspectionAngle(R.string.camera_inspection_item, next = true),
                    InspectionAngle(R.string.assistant_stove),
                    InspectionAngle(R.string.assistant_fridge),
                ),
            ),
            InspectionTaskRoom(R.string.property_room_bath, angleCount = 3, captured = 0),
        ),
        expandedRoom = R.string.property_room_kitchen,
    )
}
