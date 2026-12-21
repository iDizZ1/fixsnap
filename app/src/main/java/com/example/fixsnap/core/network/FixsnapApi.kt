package com.example.fixsnap.core.network

import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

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
}
