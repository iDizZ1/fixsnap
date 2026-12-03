package com.example.fixsnap.feature.assistant

import androidx.annotation.StringRes
import com.example.fixsnap.ui.components.BottomTab

data class AiHomeUiState(
    val consultations: List<AiConsultation>,
    val historyOnly: Boolean = false,
)

data class AiConsultation(
    val example: AiConsultationExample,
    @param:StringRes val title: Int,
    @param:StringRes val room: Int,
    val date: String,
    val requestNumber: Int? = null,
)

enum class AiConsultationExample { CRACK, SIPHON, OUTLET }

sealed interface AiHomeAction {
    data object NewConsultation : AiHomeAction
    data object Compare : AiHomeAction
    data object ShowHistory : AiHomeAction
    data object Back : AiHomeAction
    data object Camera : AiHomeAction
    data class OpenConsultation(val consultation: AiConsultationExample) : AiHomeAction
    data class Tab(val tab: BottomTab) : AiHomeAction
}
