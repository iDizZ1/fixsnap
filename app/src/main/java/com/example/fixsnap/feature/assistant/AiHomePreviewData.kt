package com.example.fixsnap.feature.assistant

import com.example.fixsnap.R

object AiHomePreviewData {
    val Home = AiHomeUiState(
        consultations = listOf(
            AiConsultation(AiConsultationExample.CRACK, R.string.assistant_crack_name, R.string.property_room_entry, "14.10.2026"),
            AiConsultation(AiConsultationExample.SIPHON, R.string.assistant_siphon_wear, R.string.property_room_kitchen, "02.10.2026", requestNumber = 18),
            AiConsultation(AiConsultationExample.OUTLET, R.string.assistant_history_outlet, R.string.property_room_bedroom, "18.09.2026"),
        ),
    )
}
