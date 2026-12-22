package com.example.fixsnap.core.network

import com.google.gson.annotations.SerializedName

data class ContractDto(
    val id: String,
    @SerializedName("property_id") val propertyId: String? = null,
    val status: String,
    val role: String? = null,
    @SerializedName("inventory_id") val inventoryId: String? = null,
    @SerializedName("inventory_revision") val inventoryRevision: Long? = null,
    @SerializedName("allowed_actions") val allowedActions: List<String> = emptyList(),
)
data class ContractListDto(val items: List<ContractDto> = emptyList(), val total: Int = 0, val limit: Int = 20, val offset: Int = 0)
data class ParticipantDto(val id: String, val phone: String? = null, val role: String? = null, val status: String? = null)
data class ParticipantListDto(val items: List<ParticipantDto> = emptyList())

data class ContractCreateRequest(
    @SerializedName("starts_on") val startsOn: String,
    @SerializedName("ends_on") val endsOn: String,
    @SerializedName("monthly_rent") val monthlyRent: String? = null,
    @SerializedName("deposit_amount") val depositAmount: String? = null,
    val timezone: String,
)
data class ContractCreatedDto(val contract: ContractDto? = null, @SerializedName("contract_id") val contractId: String? = null)

data class InventoryDto(
    @SerializedName("contract_id") val contractId: String,
    val id: String? = null,
    val status: String? = null,
    val revision: Long = 1,
    val rooms: List<RoomDto> = emptyList(),
)
data class RoomDto(val id: String, val name: String, val sortOrder: Int = 0, val items: List<ItemDto> = emptyList())
data class ItemDto(val id: String, val name: String, val condition: String? = null, val notes: String? = null)
data class RoomCreateRequest(val name: String, @SerializedName("expected_revision") val expectedRevision: Long? = null)
data class ItemCreateRequest(val name: String, val condition: String? = null, @SerializedName("expected_revision") val expectedRevision: Long? = null)
data class RevisionDto(@SerializedName("inventory_revision") val inventoryRevision: Long)

data class ActDto(val id: String, @SerializedName("revision_number") val revisionNumber: Int? = null, val status: String, @SerializedName("allowed_actions") val allowedActions: List<String> = emptyList())
data class ActListDto(val items: List<ActDto> = emptyList(), val total: Int = 0)
data class PrepareActRequest(@SerializedName("expected_version") val expectedVersion: Int? = null)
data class SignatureChallengeRequest(@SerializedName("expected_version") val expectedVersion: Int)
data class SignatureChallengeDto(@SerializedName("challenge_id") val challengeId: String, @SerializedName("resend_after") val resendAfter: Int? = null)
data class SignActRequest(val code: String, @SerializedName("expected_version") val expectedVersion: Int)
data class ActMutationDto(val act: ActDto? = null, @SerializedName("revision_id") val revisionId: String? = null)

data class DocumentDto(val id: String, val state: String, val kind: String? = null, val failure: String? = null)
data class DocumentListDto(val items: List<DocumentDto> = emptyList(), val total: Int = 0)
data class DocumentRequest(@SerializedName("template_version") val templateVersion: String)
data class NotificationDto(val id: String, val title: String? = null, val body: String? = null, @SerializedName("is_read") val isRead: Boolean = false)
data class NotificationListDto(val items: List<NotificationDto> = emptyList(), val total: Int = 0)


data class InvitationCreateRequest(@SerializedName("recipient_phone") val recipientPhone: String)
data class InvitationCredentials(val code: String? = null, val token: String? = null)
data class InvitationIssuedDto(
    val id: String,
    val code: String,
    val token: String,
    @SerializedName("invite_url") val inviteUrl: String? = null,
    @SerializedName("expires_at") val expiresAt: String? = null,
)
data class InvitationPreviewDto(@SerializedName("invitation_id") val invitationId: String, val city: String, @SerializedName("expires_at") val expiresAt: String)
data class InvitationAcceptedDto(@SerializedName("invitation_id") val invitationId: String, @SerializedName("contract_id") val contractId: String, @SerializedName("property_id") val propertyId: String, val role: String)
