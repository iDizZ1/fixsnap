package com.example.fixsnap.feature.requests

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.RequestStatus

data class RequestDetailUiState(
    val number: Int?,
    @param:StringRes val title: Int,
    @param:StringRes val location: Int,
    val status: RequestStatus,
    val content: RequestDetailContent,
    val urgent: Boolean = false,
)

sealed interface RequestDetailContent {
    data class Owner(
        val photos: List<String>,
        val assessment: RequestAssessment,
        val timeline: List<RequestEvent> = emptyList(),
        @param:StringRes val reporter: Int? = null,
        @param:StringRes val description: Int? = null,
        val selectedPhoto: Int = 0,
        val comment: String = "",
    ) : RequestDetailContent

    data class Repair(
        val before: String,
        val after: String,
        val assessment: RequestAssessment,
        val ownerResponseAt: String?,
        val stepsDone: Int,
        val stepsTotal: Int,
        val helpful: Boolean? = null,
        @param:StringRes val instructionSummary: Int? = null,
    ) : RequestDetailContent
}

data class RequestAssessment(
    @param:StringRes val title: Int,
    @param:StringRes val description: Int,
    val confidence: Int? = null,
    @param:StringRes val effort: Int? = null,
    @param:StringRes val cost: Int? = null,
    val showInstruction: Boolean = false,
)

data class RequestEvent(@param:StringRes val title: Int, @param:StringRes val description: Int)

sealed interface RequestDetailAction {
    enum class Tap : RequestDetailAction {
        BACK, MORE, NEXT_PHOTO, INSTRUCTION, SEND_COMMENT, CALL, COMPENSATE, REJECT, CLOSE,
        CONFIRM_REPAIR, ADD_PHOTO, RETAKE, CANCEL,
    }
    data class EditComment(val text: String) : RequestDetailAction
    data class Feedback(val helpful: Boolean) : RequestDetailAction
}
