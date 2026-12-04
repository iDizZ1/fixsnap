package com.example.fixsnap.feature.requests

import com.example.fixsnap.R
import com.example.fixsnap.domain.model.RequestStatus
import com.example.fixsnap.feature.assistant.RepairStepPreviewData

internal object RequestDetailPreviewData {
    val OwnerReply = RequestDetailUiState(
        18, R.string.requests_leak, R.string.requests_leak_detail, RequestStatus.WITH_OWNER,
        RequestDetailContent.Owner(
            photos = listOf("20.10.2026 · 11:20:14", "20.10.2026 · 11:20:19", "20.10.2026 · 11:20:23"),
            reporter = R.string.requests_tenant_today,
            description = R.string.requests_leak_note,
            assessment = RequestAssessment(
                R.string.requests_ai_title, R.string.requests_leak_diagnosis, 82,
                R.string.requests_leak_duration, R.string.requests_plumber, showInstruction = true,
            ),
            timeline = listOf(
                RequestEvent(R.string.requests_created, R.string.requests_created_by),
                RequestEvent(R.string.requests_self_repair, R.string.requests_ai_time),
                RequestEvent(R.string.requests_sent, R.string.requests_sent_by),
            ),
        ),
    )
    val Repair = RequestDetailUiState(
        17, R.string.requests_crack, R.string.requests_crack_detail, RequestStatus.IN_PROGRESS,
        RequestDetailContent.Repair(
            before = "14.10 · 18:05",
            after = "20.10 · 13:02",
            assessment = RequestAssessment(R.string.requests_ai_crack, R.string.requests_ai_comparison, 87),
            ownerResponseAt = "14.10.2026, 19:30",
            stepsDone = 5,
            stepsTotal = 5,
            helpful = true,
            instructionSummary = R.string.requests_repair_summary,
        ),
    )
    val SiphonRepair = Repair.copy(
        number = OwnerReply.number,
        title = OwnerReply.title,
        location = OwnerReply.location,
        content = (Repair.content as RequestDetailContent.Repair).copy(
            before = (OwnerReply.content as RequestDetailContent.Owner).photos.first(),
            assessment = RequestAssessment(R.string.requests_ai_title, R.string.requests_ai_comparison),
            ownerResponseAt = null,
            stepsDone = RepairStepPreviewData.SiphonGuide.steps.size,
            stepsTotal = RepairStepPreviewData.SiphonGuide.steps.size,
            helpful = null,
        ),
    )

    val Outlet = RequestDetailUiState(
        null, R.string.requests_outlet, R.string.requests_outlet_location, RequestStatus.WITH_OWNER,
        RequestDetailContent.Owner(
            photos = listOf("20.10.2026 · 12:41:00"),
            assessment = RequestAssessment(R.string.requests_ai_title, R.string.requests_outlet_ai),
        ),
        urgent = true,
    )
}
