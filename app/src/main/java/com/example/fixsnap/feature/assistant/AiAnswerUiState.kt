package com.example.fixsnap.feature.assistant

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.RepairDifficulty

data class AiAnswerUiState(
    val response: AiResponse,
    @param:StringRes val context: Int? = null,
    val message: AiPhotoMessage? = null,
    val input: String = "",
    val useful: Boolean? = null,
)

data class AiPhotoMessage(
    @param:StringRes val text: Int,
    val time: String,
    val analysisSeconds: Int,
    val darkPhoto: Boolean = false,
)

sealed interface AiResponse {
    data class Advice(val details: AiRepairAdvice) : AiResponse
    data class Danger(
        @param:StringRes val title: Int,
        @param:StringRes val detail: Int,
        val confidence: Int,
        @param:StringRes val price: Int,
        val requestNumber: Int,
    ) : AiResponse

    data object Unrecognized : AiResponse
    data object Loading : AiResponse
}

data class AiRepairAdvice(
    @param:StringRes val title: Int,
    @param:StringRes val detail: Int,
    val confidence: Int,
    val difficulty: RepairDifficulty,
    @param:StringRes val difficultyDetail: Int? = null,
    @param:StringRes val duration: Int,
    @param:StringRes val durationDetail: Int,
    @param:StringRes val materialsPrice: Int,
    @param:StringRes val materialsDetail: Int,
    @param:StringRes val cost: Int,
    @param:StringRes val costTitle: Int,
    @param:StringRes val professional: Int? = null,
    @param:StringRes val costMin: Int? = null,
    @param:StringRes val costMax: Int? = null,
    @param:StringRes val callProfessionalDetail: Int? = null,
    val guide: AiRepairGuide,
    val showStepDetails: Boolean = false,
)

sealed interface AiAnswerAction {
    data object Back : AiAnswerAction
    data object History : AiAnswerAction
    data object CopyDescription : AiAnswerAction
    data object RepairMyself : AiAnswerAction
    data object SendToOwner : AiAnswerAction
    data object RecordOnly : AiAnswerAction
    data object OpenRequest : AiAnswerAction
    data object CallEmergency : AiAnswerAction
    data object Retake : AiAnswerAction
    data object SendMessage : AiAnswerAction
    data class EditInput(val text: String) : AiAnswerAction
    data class Rate(val useful: Boolean) : AiAnswerAction
}
