package com.example.fixsnap.feature.acts

import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ActStatus
import com.example.fixsnap.domain.model.ChangeVerdict
import com.example.fixsnap.domain.model.Role

internal object ActPreviewData {
    val Amounts = ActAmounts(deposit = 60_000, deduction = 7_400, refund = 52_600)

    private val Inventory = listOf(ActStatistic(6, R.string.act_rooms), ActStatistic(38, R.string.act_items))
    private val Changes = listOf(
        ActChange(R.string.act_wall_stain, ChangeVerdict.DAMAGE, 3_200),
        ActChange(R.string.act_torn_upholstery, ChangeVerdict.DAMAGE, 4_200),
        ActChange(R.string.act_laminate_scratches, ChangeVerdict.NATURAL_WEAR),
    )
    private val Owner = ActSignature(
        R.string.act_owner_initials, R.string.act_owner_name, R.string.act_owner_signed_return, Role.OWNER, signed = true,
    )
    private val Tenant = ActSignature(
        R.string.act_tenant_initials, R.string.act_tenant_name, R.string.act_tenant_reminded, Role.TENANT,
    )

    val ToSign = ActUiState(
        toolbarTitle = R.string.act_return,
        title = R.string.act_return_title,
        address = R.string.act_address,
        number = "2026-045",
        status = ActStatus.AWAITING_SIGNATURE,
        content = ActContent.ToSign(Amounts, Changes),
        checkInReference = R.string.act_checkin_reference,
        statistics = Inventory + ActStatistic(3, R.string.act_changes, highlighted = true),
        signatures = listOf(Owner, Tenant.copy(name = R.string.act_tenant_you, detail = R.string.act_tenant_can_sign, isCurrentUser = true)),
    )

    val WaitingForOtherParty = ToSign.copy(
        content = ActContent.WaitingForOtherParty(Amounts, Changes + ActChange(R.string.act_sink_trap, ChangeVerdict.FIXED_EARLIER)),
        statusLabel = R.string.act_waiting_for_anna,
        checkInReference = null,
        statistics = emptyList(),
        signatures = listOf(Owner.copy(name = R.string.act_owner_you, isCurrentUser = true), Tenant),
    )

    val SignedReturn = ToSign.copy(
        address = R.string.act_return_dated,
        status = ActStatus.SIGNED_WITH_DISAGREEMENTS,
        fingerprint = R.string.act_return_fingerprint,
        checkInReference = null,
        statistics = emptyList(),
        signatures = emptyList(),
        content = ActContent.SignedReturn(
            Amounts.copy(disputed = 4_200),
            ActDisagreement(
                R.string.act_torn_sofa, R.string.act_sofa_location,
                listOf(
                    ActDisagreementPosition(R.string.act_owner_position, R.string.act_owner_sofa, Owner.initials, Owner.role),
                    ActDisagreementPosition(R.string.act_tenant_position, R.string.act_tenant_sofa, Tenant.initials, Tenant.role),
                    ActDisagreementPosition(R.string.act_ai_position, R.string.act_ai_sofa),
                ),
            ),
        ),
    )

    val SignedCheckIn = ActUiState(
        toolbarTitle = R.string.act_checkin,
        title = R.string.act_checkin_title,
        address = R.string.act_checkin_dated,
        number = "2025-112",
        status = ActStatus.SIGNED,
        fingerprint = R.string.act_checkin_fingerprint,
        statistics = Inventory + ActStatistic(214, R.string.act_photos),
        signatures = listOf(
            Owner.copy(detail = R.string.act_owner_signed_checkin),
            Tenant.copy(detail = R.string.act_tenant_signed_checkin, signed = true),
        ),
        content = ActContent.SignedCheckIn(Amounts.deposit, ActDisagreement(R.string.act_laminate, R.string.act_laminate_positions)),
    )

    fun gardenCheckIn(signed: Boolean) = ActUiState(
        toolbarTitle = R.string.act_checkin,
        title = R.string.act_checkin_title,
        address = R.string.properties_garden,
        number = "2026-031",
        status = if (signed) ActStatus.SIGNED else ActStatus.AWAITING_SIGNATURE,
        statistics = listOf(ActStatistic(5, R.string.act_rooms), ActStatistic(31, R.string.act_items)),
        content = ActContent.GardenCheckIn(signed),
    )

    val CheckInWithDisagreements = SignedCheckIn.copy(status = ActStatus.SIGNED_WITH_DISAGREEMENTS)
}
