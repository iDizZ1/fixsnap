package com.example.fixsnap.feature.room

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.ItemCondition
import com.example.fixsnap.domain.model.ReviewStatus
import com.example.fixsnap.ui.components.BottomTab

data class RoomUiState(
    @param:StringRes val name: Int,
    val itemCount: Int,
    val items: List<RoomItem>,
    val overview: RoomOverview? = null,
    @param:StringRes val subtitle: Int? = null,
    val review: RoomReview? = null,
    val signedOn: String? = null,
    val menuExpanded: Boolean = false,
    val deleteConfirmationOpen: Boolean = false,
)

data class RoomOverview(
    val photoCount: Int,
    val timestamp: String,
    val selectedPhoto: Int = 0,
)

data class RoomItem(
    @param:StringRes val name: Int,
    val photoCount: Int,
    val condition: ItemCondition,
    @param:StringRes val defect: Int? = null,
    val reviewStatus: ReviewStatus? = null,
)

data class RoomReview(val checked: Int, val disputed: Int)

sealed interface RoomAction {
    data object Back : RoomAction
    data object OpenMenu : RoomAction
    data object CloseMenu : RoomAction
    data object Rename : RoomAction
    data object AskDelete : RoomAction
    data object CancelDelete : RoomAction
    data object Delete : RoomAction
    data object CaptureOverview : RoomAction
    data object AddItem : RoomAction
    data object ConfirmAll : RoomAction
    data object Camera : RoomAction
    data class OpenItem(val item: RoomItem) : RoomAction
    data class SelectPhoto(val index: Int) : RoomAction
    data class Tab(val tab: BottomTab) : RoomAction
}
