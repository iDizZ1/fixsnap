package com.example.fixsnap.feature.onboarding

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.example.fixsnap.R

object PhoneLoginPreviewData {
    @Composable fun sample() = PhoneLoginUiState(stringResource(R.string.onboarding_sample_phone), consent = true)
}
