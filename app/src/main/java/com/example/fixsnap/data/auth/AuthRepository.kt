package com.example.fixsnap.data.auth

import com.example.fixsnap.core.network.ChallengeResponse
import com.example.fixsnap.core.network.FixsnapApi
import com.example.fixsnap.core.network.ProfileDto
import com.example.fixsnap.core.network.VerifyResponse
import com.example.fixsnap.core.session.SessionStore

class AuthRepository(private val api: FixsnapApi, private val sessions: SessionStore) {
    suspend fun issue(phone: String): ChallengeResponse = api.issueChallenge(com.example.fixsnap.core.network.ChallengeRequest(phone))
    suspend fun resend(challengeId: String): ChallengeResponse = api.resendChallenge(challengeId)
    suspend fun verify(challengeId: String, code: String): VerifyResponse = api.verifyChallenge(
        com.example.fixsnap.core.network.VerifyRequest(challengeId, code),
    ).also { sessions.save(it.accessToken, it.refreshToken) }
    suspend fun currentUser(): ProfileDto = api.me()
    suspend fun logout() { runCatching { api.logout() }; sessions.clear() }
}
