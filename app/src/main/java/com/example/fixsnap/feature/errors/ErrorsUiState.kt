package com.example.fixsnap.feature.errors

import com.example.fixsnap.ui.components.BottomTab

enum class ItemUploadStatus {
    UPLOADED,
    WAITING_NETWORK,
    ERROR,
}

data class ErrorItemUiState(
    val id: String,
    val name: String,
    val status: ItemUploadStatus,
    val queueText: String? = null,
    val errorText: String? = null,
)

data class ErrorsUiState(
    val roomName: String = "Кухня",
    val isOffline: Boolean = true,
    val totalItemsCount: Int = 9,
    val items: List<ErrorItemUiState> = emptyList(),
    val pendingUploadsCount: Int = 4,
    val totalPendingUploads: Int = 4,
    val uploadedPendingCount: Int = 0,
    val failedPhotoCount: Int = 1,
    val failedPhotoItemName: String = "Холодильник",
    val failedPhotoErrorMessage: String = "ошибка сервера",
    val selectedTab: BottomTab = BottomTab.PROPERTIES,
)

sealed interface ErrorsAction {
    data object OnBackClick : ErrorsAction
    data object OnMoreClick : ErrorsAction
    data class OnRetryItemClick(val itemId: String) : ErrorsAction
    data object OnRetryFailedUploadsClick : ErrorsAction
    data class OnTabSelected(val tab: BottomTab) : ErrorsAction
    data object OnCameraClick : ErrorsAction
}
