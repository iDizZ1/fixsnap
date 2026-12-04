package com.example.fixsnap.feature.requests

import com.example.fixsnap.R
import com.example.fixsnap.domain.model.RequestStatus

internal object RequestsListPreviewData {
    private val outlet = RequestSummary(
        R.string.requests_outlet, R.string.requests_outlet_location, "12:41", RequestStatus.WITH_OWNER,
        R.string.requests_outlet_ai, RequestSample.OUTLET, urgent = true,
    )
    private val leak = RequestSummary(
        R.string.requests_leak, R.string.requests_leak_location, "11:20", RequestStatus.NEW,
        R.string.requests_leak_ai, RequestSample.LEAK,
    )
    private val crack = RequestSummary(
        R.string.requests_crack, R.string.requests_crack_location, "14.10", RequestStatus.IN_PROGRESS,
        R.string.requests_crack_progress, RequestSample.CRACK, aiNote = false,
    )
    val Open = RequestsListUiState(
        R.string.properties_forest, actCount = 2,
        entries = listOf(
            outlet, leak, crack,
            crack.copy(time = "08.10", status = RequestStatus.RESOLVED, sample = null, note = R.string.requests_ai_crack),
            leak.copy(time = "05.10", status = RequestStatus.RESOLVED, sample = null),
            outlet.copy(time = "28.09", status = RequestStatus.RESOLVED, sample = null, urgent = false),
            leak.copy(time = "12.09", status = RequestStatus.REJECTED, sample = null),
            crack.copy(time = "02.09", status = RequestStatus.RESOLVED, sample = null, note = R.string.requests_ai_crack),
        ),
    )
    val Closed = Open.copy(filter = RequestFilter.CLOSED)
}
