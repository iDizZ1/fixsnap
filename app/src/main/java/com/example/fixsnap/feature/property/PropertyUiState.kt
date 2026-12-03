package com.example.fixsnap.feature.property

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.ContractStatus
import com.example.fixsnap.domain.model.Role

data class PropertyUiState(
    @param:StringRes val address: Int,
    @param:StringRes val details: Int,
    val status: ContractStatus,
    val role: Role,
    val owner: PropertyParticipant,
    val tenant: PropertyParticipant?,
    val rooms: List<PropertyRoom>,
    val roomCount: Int,
    val itemCount: Int,
    val photoCount: Int,
    val actCount: Int = 0,
    val requestCount: Int? = null,
    val disputes: Int = 0,
    val inventorySigned: Boolean = false,
    val activeTab: PropertyTab = PropertyTab.INVENTORY,
    val history: List<PropertyHistoryGroup> = emptyList(),
    val ownerMenuOpen: Boolean = false,
)

data class PropertyParticipant(@param:StringRes val name: Int, @param:StringRes val initials: Int)

data class PropertyRoom(
    @param:StringRes val name: Int,
    val items: Int = 0,
    val photos: Int = 0,
    val badge: PropertyRoomBadge = PropertyRoomBadge.Complete,
)

sealed interface PropertyRoomBadge {
    data object Complete : PropertyRoomBadge
    data object Problem : PropertyRoomBadge
    data object NoPhotos : PropertyRoomBadge
    data class Changes(val count: Int) : PropertyRoomBadge
    data class Disputed(val count: Int) : PropertyRoomBadge
    data class Progress(val captured: Int, val total: Int) : PropertyRoomBadge
}

data class PropertyHistoryGroup(val date: String?, val events: List<PropertyHistoryEvent>)

data class PropertyHistoryEvent(
    val kind: PropertyHistoryKind,
    @param:StringRes val title: Int,
    @param:StringRes val details: Int,
    val time: String,
)

enum class PropertyHistoryKind { COMPARISON, URGENT, CHECKOUT, REQUEST, INSPECTION, SIGNATURE, EDIT, REVIEW }
enum class PropertyTab { INVENTORY, ACTS, REQUESTS, HISTORY }
enum class OwnerMenuOption { EDIT, REQUEST_INSPECTION, NEW_CONTRACT, DELETE_DRAFT }

enum class PropertyPrimaryAction {
    CONTINUE_INVENTORY, INVITE_TENANT, SEND_FOR_REVIEW, REMIND_TENANT, REVIEW_INVENTORY,
    RESOLVE_DISPUTES, WAIT_FOR_OWNER, SIGN_CHECKIN, COMPARE, REPORT_PROBLEM,
    START_CHECKOUT, OPEN_CHECKOUT_ACT, DOWNLOAD_CHECKOUT_ACT,
}

internal fun primaryAction(status: ContractStatus, role: Role): PropertyPrimaryAction? {
    val owner = role == Role.OWNER
    return when (status) {
        ContractStatus.DRAFT_INVENTORY -> PropertyPrimaryAction.CONTINUE_INVENTORY.takeIf { owner }
        ContractStatus.NO_TENANT -> PropertyPrimaryAction.INVITE_TENANT.takeIf { owner }
        ContractStatus.INVENTORY_READY -> PropertyPrimaryAction.SEND_FOR_REVIEW.takeIf { owner }
        ContractStatus.UNDER_REVIEW -> if (owner) PropertyPrimaryAction.REMIND_TENANT else PropertyPrimaryAction.REVIEW_INVENTORY
        ContractStatus.HAS_DISPUTES -> if (owner) PropertyPrimaryAction.RESOLVE_DISPUTES else PropertyPrimaryAction.WAIT_FOR_OWNER
        ContractStatus.READY_TO_SIGN -> PropertyPrimaryAction.SIGN_CHECKIN
        ContractStatus.ACTIVE -> if (owner) PropertyPrimaryAction.COMPARE else PropertyPrimaryAction.REPORT_PROBLEM
        ContractStatus.CHECKOUT_WINDOW -> PropertyPrimaryAction.START_CHECKOUT
        ContractStatus.CHECKOUT_ACT_PENDING -> PropertyPrimaryAction.OPEN_CHECKOUT_ACT
        ContractStatus.ARCHIVED -> PropertyPrimaryAction.DOWNLOAD_CHECKOUT_ACT
    }
}

sealed interface PropertyAction {
    data object Back : PropertyAction
    data object Share : PropertyAction
    data object OpenOwnerMenu : PropertyAction
    data object CloseOwnerMenu : PropertyAction
    data object InviteTenant : PropertyAction
    data object AddRoom : PropertyAction
    data class OpenRoom(val room: PropertyRoom) : PropertyAction
    data class SelectTab(val tab: PropertyTab) : PropertyAction
    data class Primary(val action: PropertyPrimaryAction) : PropertyAction
    data class OwnerMenu(val option: OwnerMenuOption) : PropertyAction
}
