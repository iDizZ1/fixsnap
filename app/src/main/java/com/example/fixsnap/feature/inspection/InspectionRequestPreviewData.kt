package com.example.fixsnap.feature.inspection

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.example.fixsnap.R

object InspectionRequestPreviewData {
    @Composable
    fun request() = InspectionRequestUiState(
        address = R.string.properties_forest,
        rooms = listOf(
            InspectionRequestRoom(R.string.property_room_living, 6),
            InspectionRequestRoom(R.string.property_room_bedroom, 4),
            InspectionRequestRoom(R.string.property_room_kitchen, 5),
            InspectionRequestRoom(R.string.property_room_bath, 3),
            InspectionRequestRoom(R.string.property_room_entry, 2),
        ),
        selectedRooms = setOf(R.string.property_room_living, R.string.property_room_kitchen, R.string.property_room_bath),
        deadlines = listOf(
            InspectionDeadline(R.string.inspection_days_three, "23.10.2026"),
            InspectionDeadline(R.string.inspection_days_seven, "27.10.2026"),
            InspectionDeadline(R.string.inspection_days_fourteen, "03.11.2026"),
        ),
        selectedDeadline = 1,
        comment = stringResource(R.string.inspection_comment_sample),
    )
}
