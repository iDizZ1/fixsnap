package com.example.fixsnap.core.network

import com.google.gson.Gson
import org.junit.Assert.assertEquals
import org.junit.Test

class ApiModelsTest {
    @Test fun verifyResponseUsesSnakeCaseFields() {
        val response = Gson().fromJson(
            """{"access_token":"a","refresh_token":"r","expires_in":60,"is_new_user":true,"user":{"id":"u","phone":"+10000000000"}}""",
            VerifyResponse::class.java,
        )
        assertEquals("a", response.accessToken)
        assertEquals(true, response.isNewUser)
    }

    @Test fun propertyResponseAcceptsPropertyId() {
        val property = Gson().fromJson("""{"property_id":"p","address_line":"Test"}""", PropertyDto::class.java)
        assertEquals("p", property.propertyId)
        assertEquals("Test", property.addressLine)
    }
}
