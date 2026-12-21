package com.example.fixsnap.data.properties

import com.example.fixsnap.core.network.FixsnapApi
import com.example.fixsnap.core.network.PropertyCreateRequest
import com.example.fixsnap.core.network.PropertyCreatedDto
import com.example.fixsnap.core.network.PropertyListDto

class PropertyRepository(private val api: FixsnapApi) {
    suspend fun list(limit: Int = 20, offset: Int = 0): PropertyListDto = api.properties(limit, offset)
    suspend fun create(request: PropertyCreateRequest): PropertyCreatedDto = api.createProperty(request)
}
