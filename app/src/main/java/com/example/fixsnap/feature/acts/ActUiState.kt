package com.example.fixsnap.feature.acts

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.ActStatus
import com.example.fixsnap.domain.model.ChangeVerdict
import com.example.fixsnap.domain.model.Role

data class ActUiState(
    @param:StringRes val toolbarTitle: Int,
    @param:StringRes val title: Int,
    @param:StringRes val address: Int,
    val number: String,
    val status: ActStatus,
    val content: ActContent,
    @param:StringRes val statusLabel: Int? = null,
    @param:StringRes val checkInReference: Int? = null,
    @param:StringRes val fingerprint: Int? = null,
    val statistics: List<ActStatistic> = emptyList(),
    val signatures: List<ActSignature> = emptyList(),
)

sealed interface ActContent {
    data class GardenCheckIn(val signed: Boolean) : ActContent
    data class ToSign(val amounts: ActAmounts, val changes: List<ActChange>) : ActContent
    data class WaitingForOtherParty(val amounts: ActAmounts, val changes: List<ActChange>) : ActContent
    data class SignedReturn(val amounts: ActAmounts, val disagreement: ActDisagreement) : ActContent
    data class SignedCheckIn(val deposit: Int, val disagreement: ActDisagreement) : ActContent
}

data class ActAmounts(val deposit: Int, val deduction: Int, val refund: Int, val disputed: Int? = null)

data class ActStatistic(val count: Int, @param:StringRes val label: Int, val highlighted: Boolean = false)

data class ActChange(
    @param:StringRes val title: Int,
    val verdict: ChangeVerdict,
    val deduction: Int? = null,
)

data class ActSignature(
    @param:StringRes val initials: Int,
    @param:StringRes val name: Int,
    @param:StringRes val detail: Int,
    val role: Role,
    val isCurrentUser: Boolean = false,
    val signed: Boolean = false,
)

data class ActDisagreement(
    @param:StringRes val title: Int,
    @param:StringRes val detail: Int,
    val positions: List<ActDisagreementPosition> = emptyList(),
)

data class ActDisagreementPosition(
    @param:StringRes val title: Int,
    @param:StringRes val detail: Int,
    @param:StringRes val initials: Int? = null,
    val role: Role? = null,
)

enum class ActAction { BACK, DOWNLOAD, DISPUTE, SIGN, REMIND, REVOKE, SHARE }
