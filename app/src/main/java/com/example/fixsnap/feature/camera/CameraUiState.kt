package com.example.fixsnap.feature.camera

import androidx.annotation.StringRes

data class CameraUiState(
    @param:StringRes val room: Int,
    @param:StringRes val subject: Int,
    @param:StringRes val progressLabel: Int,
    val position: Int,
    val total: Int,
    val scene: CameraScene,
    val flashEnabled: Boolean = false,
)

sealed interface CameraScene {
    data class Capture(
        val evidence: CameraEvidence,
        val detection: CameraDetection,
        val photoCount: Int,
    ) : CameraScene

    data class QualityCheck(val brightness: Int, val minimumBrightness: Int) : CameraScene

    data class Suggestion(
        val detection: CameraDetection,
        @param:StringRes val category: Int,
        @param:StringRes val condition: Int,
        @param:StringRes val defect: Int,
        val savedOffline: Boolean,
    ) : CameraScene

    data class Inspection(
        val evidence: CameraEvidence,
        val referenceDate: String,
        val match: Int,
        val opacity: Float,
        val referenceVisible: Boolean = true,
    ) : CameraScene
}

data class CameraEvidence(val timestamp: String, val location: String, val hash: String)

data class CameraDetection(
    @param:StringRes val label: Int,
    val confidence: Int,
)

sealed interface CameraAction {
    data object Close : CameraAction
    data object ToggleFlash : CameraAction
    data object TakePhoto : CameraAction
    data object OpenLastPhoto : CameraAction
    data object SwitchLens : CameraAction
    data object Retake : CameraAction
    data object KeepPhoto : CameraAction
    data object EditSuggestion : CameraAction
    data object AcceptSuggestion : CameraAction
    data object FinishRoom : CameraAction
    data object NextItem : CameraAction
    data object ToggleReference : CameraAction
    data class ChangeOpacity(val opacity: Float) : CameraAction
}
