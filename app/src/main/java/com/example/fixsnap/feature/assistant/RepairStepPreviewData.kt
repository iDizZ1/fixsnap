package com.example.fixsnap.feature.assistant

import com.example.fixsnap.R

object RepairStepPreviewData {
    val SiphonGuide = AiRepairGuide(
        steps = listOf(
            AiRepairStep(
                title = R.string.assistant_step_basin,
                safetyNote = R.string.assistant_safety_first,
                completion = R.string.assistant_done_basin,
                materials = listOf(R.string.assistant_basin),
            ),
            AiRepairStep(
                title = R.string.assistant_step_nut,
                detail = R.string.assistant_repair_nut_detail,
                photoLabel = R.string.assistant_repair_nut_label,
                materials = listOf(R.string.assistant_basin, R.string.assistant_gloves, R.string.assistant_rag),
            ),
            AiRepairStep(R.string.assistant_step_clean),
            AiRepairStep(R.string.assistant_step_replace),
            AiRepairStep(R.string.assistant_step_tighten),
            AiRepairStep(R.string.assistant_step_check),
        ),
    )

    val CrackGuide = AiRepairGuide(
        materials = listOf(
            R.string.assistant_spatula, R.string.assistant_mesh, R.string.assistant_filler, R.string.assistant_primer,
            R.string.assistant_sandpaper, R.string.assistant_paint, R.string.assistant_roller, R.string.assistant_brush,
        ),
        steps = listOf(
            AiRepairStep(R.string.assistant_crack_step_open, R.string.assistant_crack_step_open_detail),
            AiRepairStep(R.string.assistant_crack_step_prime, R.string.assistant_crack_step_prime_detail),
            AiRepairStep(R.string.assistant_crack_step_reinforce, R.string.assistant_crack_step_reinforce_detail),
            AiRepairStep(R.string.assistant_crack_step_fill, R.string.assistant_crack_step_fill_detail),
            AiRepairStep(R.string.assistant_crack_step_paint, R.string.assistant_crack_step_paint_detail),
        ),
    )

    val SecondStep = RepairStepUiState(SiphonGuide, selectedStep = 1)
}
