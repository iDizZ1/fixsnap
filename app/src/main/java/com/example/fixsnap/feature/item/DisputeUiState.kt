package com.example.fixsnap.feature.item

import com.example.fixsnap.domain.model.ItemCondition

data class DisputeUiState(
    val item: ItemUiState,
    val photos: List<String>,
    val suggestedCondition: ItemCondition?,
    val comment: String,
    val maxPhotos: Int = 5,
) {
    val canSend: Boolean
        get() = photos.isNotEmpty() && suggestedCondition != null && comment.isNotBlank()
}

sealed interface DisputeAction {
    data object Dismiss : DisputeAction
    data object AddPhoto : DisputeAction
    data object Send : DisputeAction
    data class SelectCondition(val condition: ItemCondition) : DisputeAction
    data class EditComment(val text: String) : DisputeAction
}
