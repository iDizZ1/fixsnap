package com.example.fixsnap.feature.assistant

import androidx.annotation.StringRes

data class RepairStepUiState(
    val guide: AiRepairGuide,
    val selectedStep: Int,
    val stepsExpanded: Boolean = false,
)

data class AiRepairGuide(val steps: List<AiRepairStep>, val materials: List<Int> = emptyList())

data class AiRepairStep(
    @param:StringRes val title: Int,
    @param:StringRes val detail: Int? = null,
    @param:StringRes val safetyNote: Int? = null,
    @param:StringRes val photoLabel: Int? = null,
    @param:StringRes val completion: Int? = null,
    val materials: List<Int> = emptyList(),
)

sealed interface RepairStepAction {
    data object Close : RepairStepAction
    data object Previous : RepairStepAction
    data object Next : RepairStepAction
    data object ToggleSteps : RepairStepAction
    data object TakeAfterPhoto : RepairStepAction
    data class SelectStep(val index: Int) : RepairStepAction
}
