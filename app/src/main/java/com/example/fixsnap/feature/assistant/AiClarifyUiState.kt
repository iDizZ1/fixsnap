package com.example.fixsnap.feature.assistant

import androidx.annotation.StringRes

data class AiClarifyUiState(
    @param:StringRes val context: Int,
    val message: AiPhotoMessage,
    val confidence: Int,
    @param:StringRes val diagnosis: Int,
    @param:StringRes val detail: Int,
    @param:StringRes val question: Int,
    val questionIndex: Int,
    val questionCount: Int,
    val options: List<Int>,
    val suggestedOption: Int? = null,
    val input: String = "",
)

sealed interface AiClarifyAction {
    data object Back : AiClarifyAction
    data object History : AiClarifyAction
    data object Retake : AiClarifyAction
    data object SendMessage : AiClarifyAction
    data class Choose(val option: Int) : AiClarifyAction
    data class EditInput(val text: String) : AiClarifyAction
}
