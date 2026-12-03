package com.example.fixsnap.feature.compare

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.ChangeVerdict
import com.example.fixsnap.domain.model.ReviewStatus

data class CompareUiState(@param:StringRes val title: Int, val content: CompareContent, val subtitle: String? = null)

sealed interface CompareContent {
    data class Overview(
        val before: String,
        val after: String,
        val changes: List<CompareChange>,
        val mode: PhotoCompareMode = PhotoCompareMode.SLIDER,
        val split: Float = 0.31f,
        val reversed: Boolean = false,
    ) : CompareContent

    data class Owner(
        val changes: List<CompareChange>,
        val mismatch: AngleMismatch?,
        val possible: List<CompareChange>,
        @param:StringRes val room: Int? = null,
        val possibleExpanded: Boolean = false,
    ) : CompareContent {
        val total: Int get() = changes.size + if (mismatch == null) 0 else 1
        val marked: Int get() = changes.count { it.verdict != null }
    }

    data class Tenant(val changes: List<CompareChange>) : CompareContent {
        val remaining: Int get() = changes.count { it.response == ReviewStatus.PENDING }
    }
}

enum class PhotoCompareMode { SLIDER, SIDE_BY_SIDE, CHANGES_ONLY }

data class CompareChange(
    val number: Int,
    @param:StringRes val room: Int,
    @param:StringRes val title: Int,
    @param:StringRes val detail: Int? = null,
    val confidence: Int,
    val verdict: ChangeVerdict? = null,
    val deduction: String = "",
    @param:StringRes val estimate: Int? = null,
    @param:StringRes val relatedRequest: Int? = null,
    val response: ReviewStatus = ReviewStatus.PENDING,
    val proofDate: String? = null,
) {
    val amount: Int get() = if (verdict == ChangeVerdict.DAMAGE) deduction.filter(Char::isDigit).toIntOrNull() ?: 0 else 0
}

data class AngleMismatch(val number: Int, @param:StringRes val room: Int, @param:StringRes val title: Int)

sealed interface CompareAction {
    data object Back : CompareAction
    data object Share : CompareAction
    data object SwapPhotos : CompareAction
    data object TogglePossible : CompareAction
    data object Retake : CompareAction
    data object AddChange : CompareAction
    data object CreateAct : CompareAction
    data object SendResponse : CompareAction
    data object OpenDispute : CompareAction
    data object OpenRequest : CompareAction
    data class SelectMode(val mode: PhotoCompareMode) : CompareAction
    data class ChangeSplit(val fraction: Float) : CompareAction
    data class SelectRoom(@param:StringRes val room: Int?) : CompareAction
    data class Mark(val number: Int, val verdict: ChangeVerdict) : CompareAction
    data class EditDeduction(val number: Int, val text: String) : CompareAction
    data class Respond(val number: Int, val status: ReviewStatus) : CompareAction
    data class Comment(val number: Int) : CompareAction
}
