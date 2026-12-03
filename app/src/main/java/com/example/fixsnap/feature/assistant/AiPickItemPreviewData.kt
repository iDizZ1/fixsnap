package com.example.fixsnap.feature.assistant

import com.example.fixsnap.R
import com.example.fixsnap.domain.model.Role

object AiPickItemPreviewData {
    private val other = AiPickItem(R.string.assistant_not_in_inventory, R.string.assistant_describe)
    private val kitchen = AiPickRoom(
        R.string.property_room_kitchen,
        listOf(
            AiPickItem(R.string.camera_inspection_item, R.string.assistant_sink_details),
            AiPickItem(R.string.assistant_faucet, R.string.assistant_faucet_details, R.string.assistant_ask_owner),
            AiPickItem(R.string.assistant_stove, R.string.assistant_stove_details),
            AiPickItem(R.string.assistant_fridge, R.string.assistant_fridge_details),
            other,
        ),
    )

    val Pick = AiPickItemUiState(
        properties = listOf(
            AiPickProperty(
                R.string.properties_forest,
                Role.TENANT,
                listOf(
                    AiPickRoom(R.string.property_room_entry, listOf(other)),
                    kitchen,
                    AiPickRoom(R.string.property_room_bath, listOf(other)),
                    AiPickRoom(R.string.property_room_living, listOf(other)),
                    AiPickRoom(
                        R.string.property_room_bedroom,
                        listOf(AiPickItem(R.string.assistant_outlet, R.string.uikit_status_good), other),
                    ),
                    AiPickRoom(R.string.property_room_balcony, listOf(other)),
                ),
            ),
            AiPickProperty(
                R.string.properties_draft,
                Role.OWNER,
                listOf(
                    AiPickRoom(R.string.property_room_entry, listOf(other)),
                    kitchen,
                    AiPickRoom(R.string.property_room_living, listOf(other)),
                ),
            ),
        ),
        selectedProperty = 0,
        selectedRoom = 1,
        selectedItem = 0,
    )
}
