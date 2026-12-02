package com.example.fixsnap.feature.onboarding

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.example.fixsnap.R

object NamePreviewData {
    @Composable fun sample() = NameUiState(stringResource(R.string.onboarding_first_name), stringResource(R.string.onboarding_last_name))
}
