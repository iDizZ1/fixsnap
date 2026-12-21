package com.example.fixsnap.core.session

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

interface SessionStore {
    fun accessToken(): String?
    fun refreshToken(): String?
    fun save(accessToken: String, refreshToken: String)
    fun clear()
}

class EncryptedSessionStore(context: Context) : SessionStore {
    private val preferences = EncryptedSharedPreferences.create(
        context,
        "fixsnap_session",
        MasterKey.Builder(context).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build(),
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
    )
    override fun accessToken() = preferences.getString("access_token", null)
    override fun refreshToken() = preferences.getString("refresh_token", null)
    override fun save(accessToken: String, refreshToken: String) = preferences.edit()
        .putString("access_token", accessToken).putString("refresh_token", refreshToken).apply()
    override fun clear() { preferences.edit().clear().apply() }
}
