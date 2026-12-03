package com.example.fixsnap.feature.compare

import androidx.annotation.StringRes

data class CompareProgressUiState(
    val before: String,
    val after: String,
    val pairs: Int,
    val percentage: Int,
    val rooms: List<CompareProgressRoom>,
) {
    val ready: Boolean get() = rooms.isNotEmpty() && rooms.all { it.progress is CompareRoomProgress.Done }
}

data class CompareProgressRoom(@param:StringRes val name: Int, val progress: CompareRoomProgress)

sealed interface CompareRoomProgress {
    data class Done(val changes: Int) : CompareRoomProgress
    data class Running(val finished: Int, val total: Int) : CompareRoomProgress
    data object Queued : CompareRoomProgress
}

enum class CompareProgressAction { BACK, OPEN_MARKING }
