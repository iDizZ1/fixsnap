package com.example.fixsnap.feature.acts

internal object SignConfirmPreviewData {
    const val validCode = "123456"
    val Confirmation = SignConfirmUiState.Confirmation(ActPreviewData.ToSign, ActPreviewData.Amounts)
    val InvalidCode = SignConfirmUiState.Code(
        amounts = ActPreviewData.Amounts,
        maskedPhone = "+7 9** ***-**-21",
        digits = "481207",
        attemptsLeft = 2,
        resendTime = "0:42",
        accepted = true,
        invalid = true,
    )
}
