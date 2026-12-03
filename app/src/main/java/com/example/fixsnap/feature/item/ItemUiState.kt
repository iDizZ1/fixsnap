package com.example.fixsnap.feature.item

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.ItemCondition
import com.example.fixsnap.domain.model.ReviewStatus
import com.example.fixsnap.domain.model.Role

data class ItemUiState(
    @param:StringRes val name: Int,
    val role: Role,
    val condition: ItemCondition,
    val photoCount: Int,
    val timestamp: String? = null,
    val photoIndex: Int = 0,
    @param:StringRes val subtitle: Int? = null,
    @param:StringRes val description: Int? = null,
    val suggestedByAi: Boolean = false,
    val signed: Boolean = false,
    val rented: Boolean = false,
    val reviewStatus: ReviewStatus? = null,
    val log: List<ItemLogEntry> = emptyList(),
    val dispute: ItemDispute? = null,
)

data class ItemLogEntry(
    val kind: ItemLogKind,
    val metadata: String,
    @param:StringRes val comment: Int? = null,
    val hasPhoto: Boolean = false,
)

enum class ItemLogKind { PHOTO, TENANT_CONFIRMED, COMMENT }

data class ItemDispute(
    @param:StringRes val tenant: Int,
    @param:StringRes val initials: Int,
    @param:StringRes val comment: Int,
    val timestamp: String,
    val photoTimestamp: String,
)

sealed interface ItemAction {
    data object Back : ItemAction
    data object Share : ItemAction
    data object NextPhoto : ItemAction
    data object Dispute : ItemAction
    data object Confirm : ItemAction
    data object Reply : ItemAction
    data object KeepCondition : ItemAction
    data object AcceptRevision : ItemAction
    data object ReportProblem : ItemAction
    data object AddPhoto : ItemAction
    data object Delete : ItemAction
    data class SelectCondition(val condition: ItemCondition) : ItemAction
}
