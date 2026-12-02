package com.example.fixsnap.feature.properties

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.ContractStatus
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.ui.components.BottomTab

data class PropertiesUiState(
    val featured: PropertyCardData? = null,
    val cards: List<PropertyCardData> = emptyList(),
    val alerts: List<PropertyAlert> = emptyList(),
    val catalog: Boolean = false,
    val cameraOpen: Boolean = false,
    val filter: Role? = null,
    val archiveExpanded: Boolean = false,
    val archived: PropertyCardData? = null,
) {
    val empty get() = featured == null && cards.isEmpty()
}

data class PropertyCardData(
    @StringRes val address: Int,
    @StringRes val detail: Int,
    val role: Role,
    val status: ContractStatus,
    val progress: Int? = null,
)

enum class PropertyAlert { CHANGES, LEAK, URGENT, SIGNATURE, DISPUTES, INSPECTION }
enum class CameraTask { PROBLEM, INVENTORY, INSPECTION }

sealed interface PropertiesAction {
    data class Filter(val role: Role?) : PropertiesAction
    data class Open(val status: ContractStatus) : PropertiesAction
    data class Alert(val alert: PropertyAlert) : PropertiesAction
    data class Tab(val tab: BottomTab) : PropertiesAction
    data class Capture(val task: CameraTask) : PropertiesAction
    data object Notifications : PropertiesAction
    data object Camera : PropertiesAction
    data object CloseCamera : PropertiesAction
    data object ShowCatalog : PropertiesAction
    data object Add : PropertiesAction
    data object Invite : PropertiesAction
    data object Archive : PropertiesAction
}
