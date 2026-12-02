package com.example.fixsnap.feature.errors

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.BottomTab

object ErrorsPreviewData {
    @Composable
    fun defaultState() = ErrorsUiState(
            roomName = stringResource(R.string.n15d_room_kitchen),
            isOffline = true,
            totalItemsCount = 9,
            items = listOf(
                ErrorItemUiState(
                    id = "1",
                    name = stringResource(R.string.n15d_item_sink),
                    status = ItemUploadStatus.UPLOADED,
                ),
                ErrorItemUiState(
                    id = "2",
                    name = stringResource(R.string.n15d_item_stove),
                    status = ItemUploadStatus.WAITING_NETWORK,
                    queueText = stringResource(R.string.n15d_status_photos_in_queue),
                ),
                ErrorItemUiState(
                    id = "3",
                    name = stringResource(R.string.n15d_item_fridge),
                    status = ItemUploadStatus.ERROR,
                    errorText = stringResource(R.string.n15d_status_error_retry),
                ),
                ErrorItemUiState(
                    id = "4",
                    name = stringResource(R.string.n15d_item_cabinets),
                    status = ItemUploadStatus.WAITING_NETWORK,
                    queueText = stringResource(R.string.n15d_status_photos_in_queue),
                ),
            ),

            totalPendingUploads = 4,
            uploadedPendingCount = 0,
            selectedTab = BottomTab.PROPERTIES,
        )
}
