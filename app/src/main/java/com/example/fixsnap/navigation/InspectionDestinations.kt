package com.example.fixsnap.navigation

import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.res.stringResource
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.composable
import androidx.navigation.navArgument
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ChangeVerdict
import com.example.fixsnap.domain.model.ReviewStatus
import com.example.fixsnap.feature.compare.CompareAction
import com.example.fixsnap.feature.compare.CompareContent
import com.example.fixsnap.feature.compare.ComparePreviewData
import com.example.fixsnap.feature.compare.CompareProgressAction
import com.example.fixsnap.feature.compare.CompareProgressPreviewData
import com.example.fixsnap.feature.compare.CompareProgressScreen
import com.example.fixsnap.feature.compare.CompareScreen
import com.example.fixsnap.feature.compare.CompareUiState
import com.example.fixsnap.feature.compare.PhotoCompareMode
import com.example.fixsnap.feature.inspection.InspectionReportAction
import com.example.fixsnap.feature.inspection.InspectionReportPreviewData
import com.example.fixsnap.feature.inspection.InspectionReportScreen
import com.example.fixsnap.feature.inspection.InspectionRequestAction
import com.example.fixsnap.feature.inspection.InspectionRequestPreviewData
import com.example.fixsnap.feature.inspection.InspectionRequestScreen
import com.example.fixsnap.feature.inspection.InspectionTaskAction
import com.example.fixsnap.feature.inspection.InspectionTaskPreviewData
import com.example.fixsnap.feature.inspection.InspectionTaskRoom
import com.example.fixsnap.feature.inspection.InspectionTaskScreen
import kotlin.time.Duration.Companion.seconds
import kotlinx.coroutines.delay

internal fun NavGraphBuilder.inspectionDestinations(navController: NavHostController) {
    composable(Routes.COMPARE_OLD) { CompareDestination(ComparePreviewData.Overview, navController) }
    composable(Routes.COMPARE_OWNER) { CompareDestination(ComparePreviewData.owner(), navController) }
    composable(Routes.COMPARE_TENANT) { CompareDestination(ComparePreviewData.tenant(), navController) }
    comparisonProgressDestination(navController)
    inspectionReportDestination(navController)
    inspectionRequestDestination(navController)
    inspectionTaskDestination(navController)
}

@Composable
private fun CompareDestination(sample: CompareUiState, navController: NavHostController) {
    val overview = sample.content as? CompareContent.Overview
    val owner = sample.content as? CompareContent.Owner
    val changes = when (val content = sample.content) {
        is CompareContent.Overview -> content.changes
        is CompareContent.Owner -> content.changes
        is CompareContent.Tenant -> content.changes
    }
    var verdicts by rememberSaveable { mutableStateOf(changes.map { it.verdict?.name.orEmpty() }.toTypedArray()) }
    var deductions by rememberSaveable { mutableStateOf(changes.map { it.deduction }.toTypedArray()) }
    var responses by rememberSaveable { mutableStateOf(changes.map { it.response.name }.toTypedArray()) }
    var room by rememberSaveable { mutableStateOf(owner?.room) }
    var possibleExpanded by rememberSaveable { mutableStateOf(owner?.possibleExpanded == true) }
    var mode by rememberSaveable { mutableStateOf(overview?.mode ?: PhotoCompareMode.SLIDER) }
    var split by rememberSaveable { mutableFloatStateOf(overview?.split ?: 0.5f) }
    var reversed by rememberSaveable { mutableStateOf(overview?.reversed == true) }
    val edited = changes.mapIndexed { index, change ->
        change.copy(
            verdict = ChangeVerdict.entries.firstOrNull { it.name == verdicts[index] },
            deduction = deductions[index],
            response = ReviewStatus.valueOf(responses[index]),
        )
    }
    val content = when (val initial = sample.content) {
        is CompareContent.Overview -> initial.copy(changes = edited, mode = mode, split = split, reversed = reversed)
        is CompareContent.Owner -> initial.copy(changes = edited, room = room, possibleExpanded = possibleExpanded)
        is CompareContent.Tenant -> initial.copy(changes = edited)
    }

    CompareScreen(sample.copy(content = content), { action ->
        when (action) {
            CompareAction.Back -> navController.popBackStack()
            CompareAction.Share, CompareAction.AddChange, is CompareAction.Comment -> Unit
            CompareAction.SwapPhotos -> reversed = !reversed
            CompareAction.TogglePossible -> possibleExpanded = !possibleExpanded
            CompareAction.Retake -> navController.navigate(Routes.CAMERA_INSPECTION_BEFORE)
            CompareAction.CreateAct -> navController.navigate(if (overview != null) Routes.COMPARE_OWNER else Routes.ACT_WAITING_SIGNATURE)
            CompareAction.SendResponse -> navController.navigate(Routes.ACT_OLD)
            CompareAction.OpenDispute -> navController.navigate(Routes.ITEM_DISPUTE_OWNER)
            CompareAction.OpenRequest -> navController.navigate(Routes.REQUEST_DETAIL_OWNER)
            is CompareAction.SelectMode -> mode = action.mode
            is CompareAction.ChangeSplit -> split = action.fraction
            is CompareAction.SelectRoom -> room = action.room
            is CompareAction.Mark -> verdicts = verdicts.updated(changes.indexOfFirst { it.number == action.number }, action.verdict.name)
            is CompareAction.EditDeduction -> {
                val text = action.text.filter { it.isDigit() || it == ' ' || it == '\u00a0' }.take(12)
                deductions = deductions.updated(changes.indexOfFirst { it.number == action.number }, text)
            }
            is CompareAction.Respond -> responses = responses.updated(changes.indexOfFirst { it.number == action.number }, action.status.name)
        }
    })
}

private fun Array<String>.updated(index: Int, value: String): Array<String> =
    if (index in indices) copyOf().apply { this[index] = value } else this

private fun NavGraphBuilder.comparisonProgressDestination(navController: NavHostController) {
    composable(Routes.LOADING_COMPARE) { entry ->
        var completed by rememberSaveable { mutableStateOf(value = false) }
        LaunchedEffect(entry) {
            if (!completed) {
                delay(3.seconds)
                completed = true
            }
        }
        val state = if (completed) CompareProgressPreviewData.Completed else CompareProgressPreviewData.Loading
        CompareProgressScreen(state, { action ->
            when (action) {
                CompareProgressAction.BACK -> navController.popBackStack()
                CompareProgressAction.OPEN_MARKING -> navController.navigate(Routes.COMPARE_OWNER) {
                    popUpTo(Routes.LOADING_COMPARE) { inclusive = true }
                }
            }
        })
    }
}

private fun NavGraphBuilder.inspectionReportDestination(navController: NavHostController) {
    composable(Routes.INSPECTION_REPORT) {
        val sample = InspectionReportPreviewData.Report
        var selected by rememberSaveable { mutableStateOf(sample.change.verdict) }
        var expanded by rememberSaveable { mutableStateOf(sample.possibleExpanded) }
        InspectionReportScreen(sample.copy(change = sample.change.copy(verdict = selected), possibleExpanded = expanded), { action ->
            when (action) {
                InspectionReportAction.Back -> navController.popBackStack()
                InspectionReportAction.Share -> Unit
                InspectionReportAction.Save -> {
                    if (!navController.popBackStack(Routes.INSPECTION_TASK, inclusive = false)) navController.popBackStack()
                }
                InspectionReportAction.TogglePossible -> expanded = !expanded
                is InspectionReportAction.Mark -> selected = action.verdict
            }
        })
    }
}

private fun NavGraphBuilder.inspectionRequestDestination(navController: NavHostController) {
    composable(Routes.INSPECTION_REQUEST) {
        val sample = InspectionRequestPreviewData.request()
        var rooms by rememberSaveable { mutableStateOf(sample.selectedRooms.toIntArray()) }
        var deadline by rememberSaveable { mutableIntStateOf(sample.selectedDeadline) }
        var comment by rememberSaveable { mutableStateOf(sample.comment) }
        InspectionRequestScreen(sample.copy(selectedRooms = rooms.toSet(), selectedDeadline = deadline, comment = comment), { action ->
            when (action) {
                InspectionRequestAction.Back -> navController.popBackStack()
                InspectionRequestAction.SelectAll -> rooms = sample.rooms.map { it.name }.toIntArray()
                InspectionRequestAction.Send -> navController.navigate(
                    "${Routes.INSPECTION_TASK}?rooms=${rooms.joinToString(",")}&deadline=$deadline&comment=${Uri.encode(comment)}",
                )
                is InspectionRequestAction.ToggleRoom -> rooms =
                    if (action.room in rooms) rooms.filterNot { it == action.room }.toIntArray() else rooms + action.room
                is InspectionRequestAction.SelectDeadline -> deadline = action.option
                is InspectionRequestAction.EditComment -> comment = action.text
            }
        })
    }
}

private fun NavGraphBuilder.inspectionTaskDestination(navController: NavHostController) {
    composable(
        "${Routes.INSPECTION_TASK}?rooms={rooms}&deadline={deadline}&comment={comment}",
        arguments = listOf(
            navArgument("rooms") { defaultValue = "" },
            navArgument("deadline") {
                type = NavType.IntType
                defaultValue = 1
            },
            navArgument("comment") { defaultValue = "" },
        ),
    ) { entry ->
        val sample = InspectionTaskPreviewData.task()
        val requestSample = InspectionRequestPreviewData.request()
        val roomIds = entry.arguments?.getString("rooms").orEmpty().split(',').mapNotNull { it.toIntOrNull() }.toSet()
        val deadline = requestSample.deadlines.getOrNull(entry.arguments?.getInt("deadline") ?: 1)
        val demoRooms = sample.rooms.associateBy { it.name }
        val initialRooms = if (roomIds.isEmpty()) sample.rooms else requestSample.rooms.filter { it.name in roomIds }.map { room ->
            demoRooms[room.name] ?: InspectionTaskRoom(room.name, room.angles, captured = 0)
        }
        val rooms = initialRooms.map { room ->
            val captured by entry.savedStateHandle.getStateFlow("captured/${room.name}", room.captured).collectAsState()
            room.copy(captured = captured, angles = room.angles.mapIndexed { index, angle ->
                angle.copy(next = index == captured, capturedAt = angle.capturedAt ?: sample.captureTime.takeIf { index < captured })
            })
        }
        val taskComment = if (roomIds.isEmpty()) {
            sample.comment
        } else {
            entry.arguments?.getString("comment")?.takeIf(String::isNotBlank)
                ?.let { stringResource(R.string.inspection_task_comment_format, it) }
        }
        var expanded by rememberSaveable { mutableStateOf(sample.expandedRoom?.takeIf { id -> rooms.any { it.name == id } }) }
        val state = sample.copy(
            rooms = rooms,
            dueDate = deadline?.date?.substringBeforeLast('.') ?: sample.dueDate,
            daysLeft = deadline?.label ?: sample.daysLeft,
            comment = taskComment,
            expandedRoom = expanded,
        )
        InspectionTaskScreen(state, { action ->
            when (action) {
                InspectionTaskAction.Back -> navController.popBackStack()
                InspectionTaskAction.ContinueCapture, is InspectionTaskAction.CaptureAngle -> {
                    val room = rooms.firstOrNull {
                        it.captured < it.angleCount && (action !is InspectionTaskAction.CaptureAngle || it.name == expanded)
                    }
                    if (room != null) {
                        val subject = room.angles.getOrNull(room.captured)?.title ?: R.string.inspection_angle_overview
                        navController.navigate("${Routes.CAMERA_INSPECTION_BEFORE}?room=${room.name}&subject=$subject&angle=${room.captured + 1}&total=${room.angleCount}")
                    }
                }
                InspectionTaskAction.Send -> navController.navigate(Routes.INSPECTION_REPORT)
                is InspectionTaskAction.ToggleRoom -> expanded = if (expanded == action.room) null else action.room
            }
        })
    }
}
