package com.example.fixsnap.feature.assistant

import com.example.fixsnap.R

object AiClarifyPreviewData {
    val Question = AiClarifyUiState(
        context = R.string.assistant_kitchen_context,
        message = AiPhotoMessage(R.string.assistant_clarify_message, "11:18", analysisSeconds = 3),
        confidence = 64,
        diagnosis = R.string.assistant_clarify_diagnosis,
        detail = R.string.assistant_clarify_diagnosis_detail,
        question = R.string.assistant_clarify_question,
        questionIndex = 1,
        questionCount = 2,
        options = listOf(R.string.assistant_only_when_on, R.string.assistant_always_leaks, R.string.assistant_unknown_answer),
        suggestedOption = 0,
    )
}
