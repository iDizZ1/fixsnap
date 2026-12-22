package com.example.fixsnap.core.network

import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.Part
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query
import okhttp3.MultipartBody
import okhttp3.RequestBody

interface FixsnapApi {
    @POST("api/v1/auth/sms/challenges")
    suspend fun issueChallenge(@Body body: ChallengeRequest): ChallengeResponse

    @POST("api/v1/auth/sms/challenges/{challengeId}/resend")
    suspend fun resendChallenge(@Path("challengeId") challengeId: String): ChallengeResponse

    @POST("api/v1/auth/sms/verify")
    suspend fun verifyChallenge(@Body body: VerifyRequest): VerifyResponse

    @POST("api/v1/auth/refresh")
    suspend fun refresh(@Body body: RefreshRequest): TokenResponse

    @POST("api/v1/auth/logout")
    suspend fun logout(): Response<Unit>

    @GET("api/v1/users/me")
    suspend fun me(): ProfileDto

    @GET("api/v1/properties")
    suspend fun properties(@Query("limit") limit: Int = 20, @Query("offset") offset: Int = 0): PropertyListDto

    @POST("api/v1/properties")
    suspend fun createProperty(@Body body: PropertyCreateRequest): PropertyCreatedDto

    @GET("api/v1/contracts")
    suspend fun contracts(@Query("limit") limit: Int = 20, @Query("offset") offset: Int = 0): ContractListDto

    @GET("api/v1/contracts/{contractId}")
    suspend fun contract(@Path("contractId") contractId: String): ContractDto

    @GET("api/v1/contracts/{contractId}/participants")
    suspend fun participants(@Path("contractId") contractId: String): ParticipantListDto

    @GET("api/v1/contracts/{contractId}/inventory")
    suspend fun inventory(@Path("contractId") contractId: String): InventoryDto

    @POST("api/v1/contracts/{contractId}/inventory/rooms")
    suspend fun addRoom(@Path("contractId") contractId: String, @Body body: RoomCreateRequest): RoomDto

    @POST("api/v1/contracts/{contractId}/inventory/rooms/{roomId}/items")
    suspend fun addItem(@Path("contractId") contractId: String, @Path("roomId") roomId: String, @Body body: ItemCreateRequest): ItemDto

    @GET("api/v1/contracts/{contractId}/acts")
    suspend fun acts(@Path("contractId") contractId: String): ActListDto

    @POST("api/v1/contracts/{contractId}/acts/move-in/prepare")
    suspend fun prepareAct(@Path("contractId") contractId: String, @Body body: PrepareActRequest): ActMutationDto

    @POST("api/v1/contracts/{contractId}/acts/{revisionId}/signature-challenges")
    suspend fun issueSignatureChallenge(@Path("contractId") contractId: String, @Path("revisionId") revisionId: String, @Body body: SignatureChallengeRequest): SignatureChallengeDto

    @POST("api/v1/contracts/{contractId}/acts/{revisionId}/sign")
    suspend fun signAct(@Path("contractId") contractId: String, @Path("revisionId") revisionId: String, @Body body: SignActRequest): ActMutationDto

    @GET("api/v1/contracts/{contractId}/documents")
    suspend fun documents(@Path("contractId") contractId: String, @Query("limit") limit: Int = 20): DocumentListDto

    @GET("api/v1/notifications/")
    suspend fun notifications(@Query("limit") limit: Int = 20): NotificationListDto

    @POST("api/v1/notifications/read-all")
    suspend fun readAllNotifications(): Response<Unit>

    @Multipart
    @POST("api/v1/contracts/{contractId}/inventory/items/{itemId}/photos")
    suspend fun uploadItemPhoto(
        @Path("contractId") contractId: String,
        @Path("itemId") itemId: String,
        @Part file: MultipartBody.Part,
        @Part("client_upload_id") clientUploadId: RequestBody,
        @Part("expected_revision") expectedRevision: RequestBody,
        @Part("source") source: RequestBody,
    ): Map<String, Any?>

    @POST("api/v1/contracts/{contractId}/invitations")
    suspend fun issueInvitation(@Path("contractId") contractId: String, @Body body: InvitationCreateRequest): InvitationIssuedDto

    @POST("api/v1/invitations/preview")
    suspend fun previewInvitation(@Body body: InvitationCredentials): InvitationPreviewDto

    @POST("api/v1/invitations/accept")
    suspend fun acceptInvitation(@Body body: InvitationCredentials): InvitationAcceptedDto
}
