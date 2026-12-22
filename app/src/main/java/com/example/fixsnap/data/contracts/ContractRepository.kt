package com.example.fixsnap.data.contracts

import com.example.fixsnap.core.network.ContractDto
import com.example.fixsnap.core.network.FixsnapApi
import com.example.fixsnap.core.network.InventoryDto

class ContractRepository(private val api: FixsnapApi) {
    suspend fun list() = api.contracts()
    suspend fun get(contractId: String): ContractDto = api.contract(contractId)
    suspend fun participants(contractId: String) = api.participants(contractId)
    suspend fun inventory(contractId: String): InventoryDto = api.inventory(contractId)
    suspend fun acts(contractId: String) = api.acts(contractId)
}
