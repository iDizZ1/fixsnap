package com.example.fixsnap.feature.item

import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ItemCondition
import com.example.fixsnap.domain.model.ReviewStatus
import com.example.fixsnap.domain.model.Role

object ItemPreviewData {
    val TenantReview = ItemUiState(
        name = R.string.room_sofa,
        role = Role.TENANT,
        condition = ItemCondition.GOOD,
        photoCount = 4,
        timestamp = "01.09.2025 · 14:32:07",
        description = R.string.item_sofa_description,
        reviewStatus = ReviewStatus.PENDING,
        log = listOf(
            ItemLogEntry(ItemLogKind.PHOTO, "Иван П. · 01.09.2025, 14:32"),
            ItemLogEntry(ItemLogKind.TENANT_CONFIRMED, "Анна К. · 01.09.2025, 15:10"),
            ItemLogEntry(ItemLogKind.COMMENT, "Анна К. · 01.09.2025, 15:12", R.string.item_sofa_comment, hasPhoto = true),
        ),
    )

    val Disputed = ItemUiState(
        name = R.string.item_laminate_at_door,
        role = Role.OWNER,
        condition = ItemCondition.GOOD,
        photoCount = 3,
        timestamp = "01.09.2025 · 14:36:12",
        subtitle = R.string.item_owner_context,
        description = R.string.item_laminate_description,
        suggestedByAi = true,
        reviewStatus = ReviewStatus.DISPUTED,
        dispute = ItemDispute(
            tenant = R.string.property_sample_tenant,
            initials = R.string.uikit_tenant_initials,
            comment = R.string.item_tenant_comment,
            timestamp = "01.09.2025, 15:08",
            photoTimestamp = "01.09 · 14:58",
        ),
    )

    val Draft = TenantReview.copy(role = Role.OWNER, reviewStatus = null, log = TenantReview.log.take(1))

    val Signed = TenantReview.copy(
        role = Role.OWNER,
        reviewStatus = ReviewStatus.CONFIRMED,
        signed = true,
        rented = true,
    )
}
