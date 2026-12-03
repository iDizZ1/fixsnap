package com.example.fixsnap.feature.inspection

import com.example.fixsnap.domain.model.ChangeVerdict
import com.example.fixsnap.feature.compare.CompareChange

data class InspectionReportUiState(
    val date: String,
    val rooms: Int,
    val pairs: Int,
    val change: CompareChange,
    val possible: List<CompareChange>,
    val possibleExpanded: Boolean = false,
)

sealed interface InspectionReportAction {
    data object Back : InspectionReportAction
    data object Share : InspectionReportAction
    data object Save : InspectionReportAction
    data object TogglePossible : InspectionReportAction
    data class Mark(val verdict: ChangeVerdict) : InspectionReportAction
}
