package com.example.fixsnap.feature.room

import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ItemCondition
import com.example.fixsnap.domain.model.ReviewStatus

object RoomPreviewData {
    private val items = listOf(
        RoomItem(R.string.room_sofa, 4, ItemCondition.GOOD, reviewStatus = ReviewStatus.CONFIRMED),
        RoomItem(R.string.room_laminate, 3, ItemCondition.WORN, R.string.room_scuffs, ReviewStatus.DISPUTED),
        RoomItem(R.string.room_window, 2, ItemCondition.EXCELLENT, reviewStatus = ReviewStatus.CONFIRMED),
        RoomItem(R.string.room_walls, 4, ItemCondition.GOOD, reviewStatus = ReviewStatus.PENDING),
    )

    val Inventory = RoomUiState(
        name = R.string.property_room_living,
        itemCount = 12,
        items = items,
        overview = RoomOverview(photoCount = 6, timestamp = "01.09.2025 · 14:32 · Лесная, 12"),
    )

    val TenantReview = Inventory.copy(
        overview = null,
        subtitle = R.string.room_review_mode,
        review = RoomReview(checked = 8, disputed = 2),
        items = items + listOf(
            RoomItem(R.string.room_table, 2, ItemCondition.DAMAGED, R.string.room_with_defect, ReviewStatus.ADDED_BY_TENANT),
            RoomItem(R.string.room_planter, 1, ItemCondition.GOOD, reviewStatus = ReviewStatus.PENDING),
        ),
    )

    val Empty = RoomUiState(
        name = R.string.property_room_bedroom,
        itemCount = 0,
        items = emptyList(),
        subtitle = R.string.room_draft_subtitle,
        menuExpanded = true,
    )

    val Signed = Inventory.copy(signedOn = "01.09.2025")
}
