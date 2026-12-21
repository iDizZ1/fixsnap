package com.example.fixsnap.core.network

import com.google.gson.annotations.SerializedName

data class ApiErrorBody(val error: ApiError? = null)
data class ApiError(
    val code: String? = null,
    val message: String? = null,
    val details: Map<String, Any?>? = null,
)

data class ChallengeRequest(val phone: String)
data class ChallengeResponse(
    @SerializedName("challenge_id") val challengeId: String,
    @SerializedName("expires_in") val expiresIn: Int? = null,
    @SerializedName("resend_after") val resendAfter: Int? = null,
)
data class VerifyRequest(
    @SerializedName("challenge_id") val challengeId: String,
    val code: String,
)
data class ProfileDto(
    val id: String,
    val phone: String,
    @SerializedName("first_name") val firstName: String? = null,
    @SerializedName("last_name") val lastName: String? = null,
)
data class VerifyResponse(
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("refresh_token") val refreshToken: String,
    @SerializedName("expires_in") val expiresIn: Int,
    val user: ProfileDto,
    @SerializedName("is_new_user") val isNewUser: Boolean,
)
data class RefreshRequest(@SerializedName("refresh_token") val refreshToken: String)
data class TokenResponse(
    @SerializedName("access_token") val accessToken: String,
    @SerializedName("refresh_token") val refreshToken: String,
    @SerializedName("expires_in") val expiresIn: Int,
)

data class PropertyDto(
    @SerializedName("property_id") val propertyId: String? = null,
    val id: String? = null,
    val city: String? = null,
    @SerializedName("address_line") val addressLine: String,
    @SerializedName("area_m2") val areaM2: String? = null,
    @SerializedName("residential_room_count") val residentialRoomCount: Int? = null,
    val timezone: String? = null,
    @SerializedName("can_edit") val canEdit: Boolean = false,
)
data class PropertyListDto(
    val items: List<PropertyDto> = emptyList(),
    val total: Int = 0,
    val limit: Int = 20,
    val offset: Int = 0,
)
data class PropertyCreateRequest(
    val city: String,
    @SerializedName("address_line") val addressLine: String,
    @SerializedName("area_m2") val areaM2: String? = null,
    @SerializedName("residential_room_count") val residentialRoomCount: Int? = null,
    val timezone: String,
)
data class PropertyCreatedDto(
    @SerializedName("property_id") val propertyId: String,
    @SerializedName("contract_id") val contractId: String,
    @SerializedName("inventory_id") val inventoryId: String,
    @SerializedName("inventory_revision") val inventoryRevision: Long,
    val property: PropertyDto,
)
