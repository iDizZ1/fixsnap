package com.example.fixsnap.data.inventory

import com.example.fixsnap.core.network.FixsnapApi
import com.example.fixsnap.core.network.ItemCreateRequest
import com.example.fixsnap.core.network.RoomCreateRequest

class InventoryRepository(private val api: FixsnapApi) {
    suspend fun load(contractId: String) = api.inventory(contractId)
    suspend fun addRoom(contractId: String, name: String, expectedRevision: Long) =
        api.addRoom(contractId, RoomCreateRequest(name, expectedRevision))
    suspend fun addItem(contractId: String, roomId: String, name: String, condition: String?, expectedRevision: Long) =
        api.addItem(contractId, roomId, ItemCreateRequest(name, condition, expectedRevision))
}
