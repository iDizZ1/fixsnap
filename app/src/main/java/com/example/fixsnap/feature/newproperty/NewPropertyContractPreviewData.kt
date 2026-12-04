package com.example.fixsnap.feature.newproperty

internal object NewPropertyContractPreviewData {
    val Contract = NewPropertyContractUiState("01.11.2026", "31.10.2027", "60 000", "28.10.2027")
    val Later = Contract.copy(fillLater = true)
}
