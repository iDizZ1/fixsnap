package com.example.fixsnap.feature.item

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ItemCondition

object DisputePreviewData {
    val attachmentTimes = listOf("20.10 · 15:12", "20.10 · 15:13", "20.10 · 15:14", "20.10 · 15:15", "20.10 · 15:16")

    @Composable
    fun form() = DisputeUiState(
        item = ItemPreviewData.TenantReview,
        photos = attachmentTimes.take(1),
        suggestedCondition = ItemCondition.WORN,
        comment = stringResource(R.string.dispute_sample_comment),
    )
}
