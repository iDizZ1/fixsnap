package com.example.fixsnap.feature.onboarding

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.example.fixsnap.R

object InviteCodePreviewData {
    const val expiredInput = "482914"
    @Composable fun sample() = InviteCodeUiState(stringResource(R.string.onboarding_sample_invite))
}
