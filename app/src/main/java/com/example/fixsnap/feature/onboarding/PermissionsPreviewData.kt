package com.example.fixsnap.feature.onboarding

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.example.fixsnap.R

object PermissionsPreviewData {
    @Composable fun sample() = PermissionsUiState(stringResource(R.string.onboarding_camera_help), stringResource(R.string.onboarding_location_help))
}
