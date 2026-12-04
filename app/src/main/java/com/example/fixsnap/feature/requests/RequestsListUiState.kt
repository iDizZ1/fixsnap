package com.example.fixsnap.feature.requests

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.RequestStatus
import com.example.fixsnap.feature.property.PropertyTab

data class RequestsListUiState(
    @param:StringRes val address: Int,
    val actCount: Int,
    val entries: List<RequestSummary>,
    val filter: RequestFilter = RequestFilter.OPEN,
)

enum class RequestFilter { OPEN, CLOSED }
enum class RequestSample { OUTLET, LEAK, CRACK }

data class RequestSummary(
    @param:StringRes val title: Int,
    @param:StringRes val location: Int,
    val time: String,
    val status: RequestStatus,
    @param:StringRes val note: Int,
    val sample: RequestSample? = null,
    val urgent: Boolean = false,
    val aiNote: Boolean = true,
) {
    val closed get() = status == RequestStatus.RESOLVED || status == RequestStatus.REJECTED
}

sealed interface RequestsListAction {
    data object Back : RequestsListAction
    data object More : RequestsListAction
    data object ReportProblem : RequestsListAction
    data class SelectFilter(val filter: RequestFilter) : RequestsListAction
    data class SelectTab(val tab: PropertyTab) : RequestsListAction
    data class Open(val sample: RequestSample) : RequestsListAction
}
