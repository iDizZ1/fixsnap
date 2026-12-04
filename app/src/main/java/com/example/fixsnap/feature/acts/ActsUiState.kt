package com.example.fixsnap.feature.acts

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.ActStatus
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.ui.components.BottomTab

data class ActsUiState(
    val properties: List<Int>,
    val acts: List<ActListEntry>,
    @param:StringRes val selectedProperty: Int? = null,
)

data class ActListEntry(
    @param:StringRes val title: Int,
    @param:StringRes val detail: Int,
    @param:StringRes val property: Int,
    val status: ActStatus,
    val role: Role,
    val date: String? = null,
    val needsYourSignature: Boolean = false,
)

sealed interface ActsAction {
    data class SelectProperty(@param:StringRes val property: Int?) : ActsAction
    data class Open(val act: ActListEntry) : ActsAction
    data class Tab(val tab: BottomTab) : ActsAction
    data object Camera : ActsAction
}
