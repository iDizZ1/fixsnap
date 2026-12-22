package com.example.fixsnap.core

import android.content.Context
import com.example.fixsnap.core.network.ApiClient
import com.example.fixsnap.core.session.EncryptedSessionStore
import com.example.fixsnap.data.auth.AuthRepository
import com.example.fixsnap.data.properties.PropertyRepository
import okhttp3.OkHttpClient

class AppDependencies(
    context: Context,
    transport: OkHttpClient = OkHttpClient(),
) {
    private val sessionStore =
        EncryptedSessionStore(context.applicationContext)

    private val api =
        ApiClient.create(sessionStore, transport)

    val authRepository =
        AuthRepository(api, sessionStore)

    val propertyRepository =
        PropertyRepository(api)

    val hasSession: Boolean
        get() = !sessionStore.accessToken().isNullOrBlank()
}