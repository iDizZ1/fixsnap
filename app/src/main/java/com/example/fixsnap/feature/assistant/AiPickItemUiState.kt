package com.example.fixsnap.feature.assistant

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.Role

data class AiPickItemUiState(
    val properties: List<AiPickProperty>,
    val selectedProperty: Int,
    val selectedRoom: Int,
    val selectedItem: Int?,
    val propertyMenuOpen: Boolean = false,
) {
    val property: AiPickProperty get() = properties[selectedProperty]
    val room: AiPickRoom get() = property.rooms[selectedRoom]
}

data class AiPickProperty(
    @param:StringRes val address: Int,
    val role: Role,
    val rooms: List<AiPickRoom>,
)

data class AiPickRoom(@param:StringRes val name: Int, val items: List<AiPickItem>)

data class AiPickItem(
    @param:StringRes val name: Int,
    @param:StringRes val detail: Int,
    @param:StringRes val note: Int? = null,
)

sealed interface AiPickItemAction {
    data object Back : AiPickItemAction
    data object TogglePropertyMenu : AiPickItemAction
    data object ClosePropertyMenu : AiPickItemAction
    data object TakePhoto : AiPickItemAction
    data class SelectProperty(val index: Int) : AiPickItemAction
    data class SelectRoom(val index: Int) : AiPickItemAction
    data class SelectItem(val index: Int) : AiPickItemAction
}
