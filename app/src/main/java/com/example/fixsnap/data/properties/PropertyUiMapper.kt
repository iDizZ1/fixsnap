package com.example.fixsnap.data.properties

import com.example.fixsnap.R
import com.example.fixsnap.core.network.PropertyDto
import com.example.fixsnap.domain.model.ContractStatus
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.feature.properties.PropertyCardData

fun PropertyDto.toCardData(): PropertyCardData = PropertyCardData(
    address = R.string.properties_remote_address,
    detail = R.string.properties_remote_detail,
    role = Role.OWNER,
    status = ContractStatus.DRAFT_INVENTORY,
)
