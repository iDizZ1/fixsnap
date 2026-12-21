package com.example.fixsnap.core.network

import com.example.fixsnap.BuildConfig
import com.example.fixsnap.core.session.SessionStore
import com.google.gson.Gson
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Response
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

class AuthInterceptor(private val sessions: SessionStore) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val token = sessions.accessToken()
        return chain.proceed(if (token.isNullOrBlank()) request else request.newBuilder()
            .header("Authorization", "Bearer $token").build())
    }
}

object ApiClient {
    private fun createRefreshClient(): FixsnapApi = Retrofit.Builder()
        .baseUrl(BuildConfig.FIXSNAP_API_BASE_URL)
        .client(OkHttpClient.Builder().build())
        .addConverterFactory(GsonConverterFactory.create(Gson()))
        .build().create(FixsnapApi::class.java)

    fun create(sessions: SessionStore): FixsnapApi {
        val logging = HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC }
        val client = OkHttpClient.Builder()
            .addInterceptor(AuthInterceptor(sessions))
            .addInterceptor(logging)
            .authenticator(TokenAuthenticator(sessions, createRefreshClient()))
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(60, TimeUnit.SECONDS)
            .build()
        return Retrofit.Builder()
            .baseUrl(BuildConfig.FIXSNAP_API_BASE_URL)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create(Gson()))
            .build()
            .create(FixsnapApi::class.java)
    }
}
