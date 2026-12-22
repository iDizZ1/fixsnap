package com.example.fixsnap.core.session

import org.junit.Assert.assertEquals
import org.junit.Test

class SessionStoreTest {
    @Test fun fakeStoreContractCanSaveAndClear() {
        val store = object : SessionStore {
            var access: String? = null
            var refresh: String? = null
            override fun accessToken() = access
            override fun refreshToken() = refresh
            override fun save(accessToken: String, refreshToken: String) { access = accessToken; refresh = refreshToken }
            override fun clear() { access = null; refresh = null }
        }
        store.save("a", "r")
        assertEquals("a", store.accessToken())
        store.clear()
        assertEquals(null, store.accessToken())
    }
}
