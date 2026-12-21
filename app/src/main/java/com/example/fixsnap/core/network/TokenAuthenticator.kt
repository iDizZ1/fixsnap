package com.example.fixsnap.core.network

import com.example.fixsnap.core.session.SessionStore
import kotlinx.coroutines.runBlocking
import okhttp3.Authenticator
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route

class TokenAuthenticator(
    private val sessions: SessionStore,
    private val refreshClient: FixsnapApi,
) : Authenticator {
    private val lock = Any()

    override fun authenticate(route: Route?, response: Response): Request? {
        if (responseCount(response) >= 2) return null
        synchronized(lock) {
            val current = sessions.accessToken()
            val used = response.request.header("Authorization")?.removePrefix("Bearer ")
            if (!current.isNullOrBlank() && current != used) {
                return response.request.newBuilder().header("Authorization", "Bearer $current").build()
            }
            val refresh = sessions.refreshToken() ?: return null
            val token = runCatching { runBlocking { refreshClient.refresh(RefreshRequest(refresh)) } }.getOrNull()
                ?: return null
            sessions.save(token.accessToken, token.refreshToken)
            return response.request.newBuilder().header("Authorization", "Bearer ${token.accessToken}").build()
        }
    }

    private fun responseCount(response: Response): Int {
        var result = 1
        var previous = response.priorResponse
        while (previous != null) { result++; previous = previous.priorResponse }
        return result
    }
}
