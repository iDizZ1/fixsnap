package com.example.fixsnap.feature.inspection

import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ChangeVerdict
import com.example.fixsnap.feature.compare.CompareChange

object InspectionReportPreviewData {
    val Report = InspectionReportUiState(
        date = "14.03.2026",
        rooms = 3,
        pairs = 14,
        change = CompareChange(
            1, R.string.property_room_kitchen, R.string.inspection_counter_chip,
            detail = R.string.inspection_counter_detail, confidence = 72, verdict = ChangeVerdict.NATURAL_WEAR,
        ),
        possible = listOf(CompareChange(2, R.string.property_room_kitchen, R.string.assistant_stove, confidence = 51)),
    )
}
