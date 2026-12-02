package com.example.fixsnap.feature.properties

import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ContractStatus
import com.example.fixsnap.domain.model.Role

object PropertiesPreviewData {
    private val draft = PropertyCardData(R.string.properties_draft, R.string.properties_draft_detail, Role.OWNER, ContractStatus.DRAFT_INVENTORY, 67)
    private val awaiting = PropertyCardData(R.string.properties_garden, R.string.properties_garden_detail, Role.TENANT, ContractStatus.READY_TO_SIGN)

    val Home = PropertiesUiState(
        featured = PropertyCardData(R.string.properties_forest, R.string.properties_forest_summary, Role.OWNER, ContractStatus.ACTIVE),
        cards = listOf(draft, awaiting),
        alerts = listOf(PropertyAlert.CHANGES, PropertyAlert.LEAK),
    )
    val Catalog = PropertiesUiState(
        cards = listOf(
            PropertyCardData(R.string.properties_forest, R.string.properties_forest_checkout, Role.OWNER, ContractStatus.CHECKOUT_WINDOW),
            awaiting,
            draft,
            PropertyCardData(R.string.properties_gagarin, R.string.properties_gagarin_detail, Role.OWNER, ContractStatus.UNDER_REVIEW),
        ),
        alerts = listOf(PropertyAlert.URGENT, PropertyAlert.CHANGES, PropertyAlert.SIGNATURE, PropertyAlert.DISPUTES, PropertyAlert.INSPECTION),
        catalog = true,
        archived = PropertyCardData(R.string.properties_forest, R.string.properties_forest_summary, Role.OWNER, ContractStatus.ARCHIVED),
    )
    val Empty = PropertiesUiState()
    val Camera = Home.copy(cameraOpen = true)
}
