package com.example.fixsnap.feature.onboarding

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import com.example.fixsnap.R

object SmsCodePreviewData {
    @Composable fun sample() = SmsCodeUiState(stringResource(R.string.onboarding_sample_sms), stringResource(R.string.onboarding_sms_sent, stringResource(R.string.onboarding_sample_phone)))
}
