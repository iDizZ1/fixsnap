package com.example.fixsnap.feature.assistant

import com.example.fixsnap.R
import com.example.fixsnap.domain.model.RepairDifficulty

object AiAnswerPreviewData {
    val Siphon = AiAnswerUiState(
        context = R.string.assistant_kitchen_context,
        response = AiResponse.Advice(
            AiRepairAdvice(
                title = R.string.assistant_siphon_title,
                detail = R.string.assistant_siphon_detail,
                confidence = 82,
                difficulty = RepairDifficulty.EASY,
                difficultyDetail = R.string.assistant_simple_tools,
                duration = R.string.assistant_siphon_time,
                durationDetail = R.string.assistant_no_drying,
                materialsPrice = R.string.assistant_siphon_material_price,
                materialsDetail = R.string.assistant_siphon_materials,
                cost = R.string.assistant_siphon_cost,
                costTitle = R.string.assistant_cost,
                professional = R.string.assistant_plumber,
                guide = RepairStepPreviewData.SiphonGuide,
            ),
        ),
    )

    val Crack = AiAnswerUiState(
        message = AiPhotoMessage(R.string.assistant_crack_message, "14:05", analysisSeconds = 3),
        response = AiResponse.Advice(
            AiRepairAdvice(
                title = R.string.assistant_crack_name,
                detail = R.string.assistant_crack_detail,
                confidence = 91,
                difficulty = RepairDifficulty.EASY,
                duration = R.string.assistant_crack_time,
                durationDetail = R.string.assistant_crack_drying,
                materialsPrice = R.string.assistant_crack_material_price,
                materialsDetail = R.string.assistant_crack_material_source,
                cost = R.string.assistant_crack_cost,
                costTitle = R.string.assistant_crack_cost_title,
                costMin = R.string.assistant_crack_cost_min,
                costMax = R.string.assistant_crack_cost_max,
                callProfessionalDetail = R.string.assistant_crack_call_pro_detail,
                guide = RepairStepPreviewData.CrackGuide,
                showStepDetails = true,
            ),
        ),
    )

    val Danger = AiAnswerUiState(
        context = R.string.assistant_outlet_context,
        message = AiPhotoMessage(R.string.assistant_outlet_message, "12:40", analysisSeconds = 2),
        response = AiResponse.Danger(
            title = R.string.assistant_outlet_diagnosis,
            detail = R.string.assistant_outlet_warning,
            confidence = 90,
            price = R.string.assistant_outlet_cost,
            requestNumber = 19,
        ),
    )

    val Unrecognized = AiAnswerUiState(
        context = R.string.assistant_bath_context,
        message = AiPhotoMessage(R.string.assistant_unrecognized_message, "21:04", analysisSeconds = 2, darkPhoto = true),
        response = AiResponse.Unrecognized,
    )

    val Loading = AiAnswerUiState(
        message = AiPhotoMessage(R.string.assistant_loading_message, "11:20", analysisSeconds = 3),
        response = AiResponse.Loading,
    )
}
