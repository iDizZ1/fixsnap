package com.example.fixsnap.feature.property

import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ContractStatus
import com.example.fixsnap.domain.model.Role

object PropertyPreviewData {
    private val owner = PropertyParticipant(R.string.property_sample_owner, R.string.uikit_owner_initials)
    private val tenant = PropertyParticipant(R.string.property_sample_tenant, R.string.uikit_tenant_initials)

    private val history = listOf(
        PropertyHistoryGroup(
            date = null,
            events = listOf(
                PropertyHistoryEvent(PropertyHistoryKind.COMPARISON, R.string.property_comparison_ready, R.string.property_comparison_detail, "12:05"),
                PropertyHistoryEvent(PropertyHistoryKind.URGENT, R.string.property_urgent_request, R.string.property_urgent_request_detail, "12:41"),
                PropertyHistoryEvent(PropertyHistoryKind.CHECKOUT, R.string.property_checkout_open, R.string.property_checkout_open_detail, "09:00"),
            ),
        ),
        PropertyHistoryGroup(
            date = "14.10.2026",
            events = listOf(PropertyHistoryEvent(PropertyHistoryKind.REQUEST, R.string.property_request, R.string.property_request_detail, "18:05")),
        ),
        PropertyHistoryGroup(
            date = "14.03.2026",
            events = listOf(PropertyHistoryEvent(PropertyHistoryKind.INSPECTION, R.string.property_inspection, R.string.property_inspection_detail, "11:30")),
        ),
        PropertyHistoryGroup(
            date = "01.09.2025",
            events = listOf(
                PropertyHistoryEvent(PropertyHistoryKind.SIGNATURE, R.string.properties_signed, R.string.property_signed_detail, "15:40"),
                PropertyHistoryEvent(PropertyHistoryKind.EDIT, R.string.property_edit_accepted, R.string.property_edit_accepted_detail, "15:20"),
                PropertyHistoryEvent(PropertyHistoryKind.REVIEW, R.string.property_review_sent, R.string.property_review_sent_detail, "14:50"),
            ),
        ),
    )

    val Active = PropertyUiState(
        address = R.string.properties_forest,
        details = R.string.property_forest_detail,
        status = ContractStatus.ACTIVE,
        role = Role.OWNER,
        owner = owner,
        tenant = tenant,
        rooms = listOf(
            PropertyRoom(R.string.property_room_living, 12, 48, PropertyRoomBadge.Changes(3)),
            PropertyRoom(R.string.property_room_bedroom, 8, 34),
            PropertyRoom(R.string.property_room_kitchen, 9, 52, PropertyRoomBadge.Problem),
            PropertyRoom(R.string.property_room_bath, 5, 28),
            PropertyRoom(R.string.property_room_entry, 4, 16),
        ),
        roomCount = 6,
        itemCount = 38,
        photoCount = 214,
        actCount = 2,
        inventorySigned = true,
        history = history,
    )

    val Draft = Active.copy(
        address = R.string.properties_draft,
        details = R.string.property_draft_detail,
        status = ContractStatus.DRAFT_INVENTORY,
        tenant = null,
        rooms = listOf(
            PropertyRoom(R.string.property_room_entry, 4, 16),
            PropertyRoom(R.string.property_room_kitchen, 9, 41),
            PropertyRoom(R.string.property_room_bath, badge = PropertyRoomBadge.Progress(3, 5)),
            PropertyRoom(R.string.property_room_living, 7, 39),
            PropertyRoom(R.string.property_room_bedroom, badge = PropertyRoomBadge.NoPhotos),
            PropertyRoom(R.string.property_room_balcony, badge = PropertyRoomBadge.NoPhotos),
        ),
        itemCount = 23,
        photoCount = 96,
        actCount = 0,
        requestCount = 0,
        inventorySigned = false,
        history = emptyList(),
    )

    val Checkout = Active.copy(status = ContractStatus.CHECKOUT_WINDOW, requestCount = 3, activeTab = PropertyTab.HISTORY)
    val TenantReview = Active.copy(
        status = ContractStatus.UNDER_REVIEW,
        role = Role.TENANT,
        address = R.string.properties_garden,
        details = R.string.acts_garden_checkin,
        owner = PropertyParticipant(R.string.property_garden_owner, R.string.property_garden_initials),
        tenant = owner,
        inventorySigned = false,
        roomCount = 5,
        itemCount = 31,
    )
    val OwnerMenu = Active.copy(ownerMenuOpen = true)

    fun forStatus(status: ContractStatus): PropertyUiState = when (status) {
        ContractStatus.DRAFT_INVENTORY, ContractStatus.NO_TENANT, ContractStatus.INVENTORY_READY ->
            Draft.copy(status = status, tenant = tenant.takeIf { status == ContractStatus.INVENTORY_READY })
        ContractStatus.READY_TO_SIGN -> TenantReview.copy(status = status)
        ContractStatus.UNDER_REVIEW, ContractStatus.HAS_DISPUTES ->
            Active.copy(
                status = status,
                inventorySigned = false,
                disputes = if (status == ContractStatus.HAS_DISPUTES) 2 else 0,
                address = R.string.properties_gagarin,
            )
        ContractStatus.ACTIVE -> Active
        ContractStatus.CHECKOUT_WINDOW -> Checkout
        ContractStatus.CHECKOUT_ACT_PENDING -> Checkout.copy(status = status)
        ContractStatus.ARCHIVED -> Checkout.copy(status = status, activeTab = PropertyTab.HISTORY)
    }
}
