package com.example.fixsnap.feature.errors

import com.example.fixsnap.ui.components.BottomTab

object ErrorsPreviewData {
    val Default = ErrorsUiState(
        roomName = "Кухня",
        isOffline = true,
        totalItemsCount = 9,
        items = listOf(
            ErrorItemUiState(
                id = "1",
                name = "Мойка и сифон",
                status = ItemUploadStatus.UPLOADED,
            ),
            ErrorItemUiState(
                id = "2",
                name = "Плита",
                status = ItemUploadStatus.WAITING_NETWORK,
                queueText = "2 фото в очереди",
            ),
            ErrorItemUiState(
                id = "3",
                name = "Холодильник",
                status = ItemUploadStatus.ERROR,
                errorText = "Ошибка · Повторить",
            ),
            ErrorItemUiState(
                id = "4",
                name = "Шкафы",
                status = ItemUploadStatus.WAITING_NETWORK,
                queueText = "2 фото в очереди",
            ),
        ),
        pendingUploadsCount = 4,
        totalPendingUploads = 4,
        uploadedPendingCount = 0,
        failedPhotoCount = 1,
        failedPhotoItemName = "Холодильник",
        failedPhotoErrorMessage = "ошибка сервера",
        selectedTab = BottomTab.PROPERTIES,
    )
}
