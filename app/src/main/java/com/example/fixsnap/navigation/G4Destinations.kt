package com.example.fixsnap.navigation

import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.navigation.NavBackStackEntry
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.composable
import androidx.navigation.navArgument
import com.example.fixsnap.R
import com.example.fixsnap.domain.model.ItemCondition
import com.example.fixsnap.domain.model.ReviewStatus
import com.example.fixsnap.feature.camera.CameraAction
import com.example.fixsnap.feature.camera.CameraPreviewData
import com.example.fixsnap.feature.camera.CameraScene
import com.example.fixsnap.feature.camera.CameraScreen
import com.example.fixsnap.feature.camera.CameraUiState
import com.example.fixsnap.feature.item.DisputeAction
import com.example.fixsnap.feature.item.DisputePreviewData
import com.example.fixsnap.feature.item.DisputeScreen
import com.example.fixsnap.feature.item.ItemAction
import com.example.fixsnap.feature.item.ItemPreviewData
import com.example.fixsnap.feature.item.ItemScreen
import com.example.fixsnap.feature.item.ItemUiState
import com.example.fixsnap.feature.room.RoomItem

private const val ATTACHMENT = "attachment"
private const val ATTACHMENT_COUNT = "mockAttachmentCount"
private const val NAME = "name"
private const val PHOTOS = "photos"
private const val CONDITION = "condition"
private const val MODE = "mode"
private const val REVIEW = "review"

private enum class ItemMode { DRAFT, REVIEW, SIGNED }

internal fun NavGraphBuilder.g4Destinations(navController: NavHostController) {
    cameraDestination(Routes.CAMERA, CameraPreviewData.Capture, navController)
    cameraDestination(Routes.CAMERA_QUALITY_CHECK, CameraPreviewData.QualityCheck, navController)
    cameraDestination(Routes.CAMERA_AI_SUGGESTION, CameraPreviewData.Suggestion, navController)
    cameraDestination(Routes.CAMERA_INSPECTION_BEFORE, CameraPreviewData.Inspection, navController)
    itemDestination(Routes.ITEM, navController)
    itemDestination(Routes.ITEM_DISPUTE_OWNER, navController)
    disputeDestination(navController)
}

private fun NavGraphBuilder.cameraDestination(
    route: String,
    sample: CameraUiState,
    navController: NavHostController,
) {
    composable(
        route = when (route) {
            Routes.CAMERA -> "$route?$ATTACHMENT={$ATTACHMENT}&repair={repair}"
            Routes.CAMERA_INSPECTION_BEFORE -> "$route?room={room}&subject={subject}&angle={angle}&total={total}"
            else -> route
        },
        arguments = when (route) {
            Routes.CAMERA -> listOf(
                navArgument(ATTACHMENT) { type = NavType.BoolType; defaultValue = false },
                navArgument("repair") { type = NavType.IntType; defaultValue = 0 },
            )
            Routes.CAMERA_INSPECTION_BEFORE -> listOf("room", "subject", "angle", "total").map { key ->
                navArgument(key) { type = NavType.IntType; defaultValue = 0 }
            }
            else -> emptyList()
        },
    ) { entry ->
        val repair = entry.arguments?.getInt("repair") ?: 0
        val forDispute = entry.arguments?.getBoolean(ATTACHMENT) == true
        val taskRoom = entry.arguments?.getInt("room") ?: 0
        val camera = if (taskRoom == 0) sample else sample.copy(
            room = taskRoom, subject = entry.arguments?.getInt("subject") ?: sample.subject,
            position = entry.arguments?.getInt("angle") ?: sample.position,
            total = entry.arguments?.getInt("total") ?: sample.total,
        )
        var flash by rememberSaveable { mutableStateOf(sample.flashEnabled) }
        val inspection = sample.scene as? CameraScene.Inspection
        var opacity by rememberSaveable { mutableFloatStateOf(inspection?.opacity ?: 0f) }
        var referenceVisible by rememberSaveable { mutableStateOf(inspection?.referenceVisible ?: false) }
        val scene = inspection?.copy(opacity = opacity, referenceVisible = referenceVisible) ?: sample.scene
        CameraScreen(camera.copy(scene = scene, flashEnabled = flash), { action ->
            when (action) {
                CameraAction.Close, CameraAction.FinishRoom -> {
                    if (route == Routes.CAMERA_INSPECTION_BEFORE || !navController.popBackStack(Routes.CAMERA, inclusive = true)) navController.popBackStack()
                }
                CameraAction.ToggleFlash -> flash = !flash
                CameraAction.TakePhoto -> when {
                    repair != 0 -> {
                        if (navController.previousBackStackEntry?.destination?.route?.substringBefore('?') == Routes.REQUEST_DETAIL_REPAIR) {
                            navController.popBackStack()
                        } else navController.navigate(Routes.repairResult(crack = repair == 2)) {
                            popUpTo(entry.destination.id) { inclusive = true }
                        }
                    }
                    forDispute -> {
                        navController.previousBackStackEntry?.savedStateHandle?.let { result ->
                            result[ATTACHMENT_COUNT] = (result.get<Int>(ATTACHMENT_COUNT) ?: 0) + 1
                        }
                        navController.popBackStack()
                    }
                    taskRoom != 0 -> {
                        navController.previousBackStackEntry?.savedStateHandle?.set("captured/$taskRoom", camera.position)
                        navController.popBackStack()
                    }
                    scene is CameraScene.Inspection -> navController.navigate(Routes.INSPECTION_REPORT)
                    else -> navController.navigate(Routes.CAMERA_QUALITY_CHECK)
                }
                CameraAction.OpenLastPhoto -> navController.navigate(Routes.ITEM)
                CameraAction.SwitchLens -> Unit
                CameraAction.Retake, CameraAction.NextItem -> {
                    if (!navController.popBackStack(Routes.CAMERA, inclusive = false)) navController.navigate(Routes.CAMERA)
                }
                CameraAction.KeepPhoto -> navController.navigate(Routes.CAMERA_AI_SUGGESTION) {
                    popUpTo(Routes.CAMERA_QUALITY_CHECK) { inclusive = true }
                }
                CameraAction.EditSuggestion, CameraAction.AcceptSuggestion -> {
                    navController.navigate(
                        itemRoute(
                            RoomItem(R.string.room_table, 1, ItemCondition.DAMAGED),
                            signed = false,
                            review = false,
                        ),
                    ) {
                        if (action == CameraAction.AcceptSuggestion) {
                            popUpTo(Routes.CAMERA_AI_SUGGESTION) { inclusive = true }
                        }
                    }
                }
                CameraAction.ToggleReference -> referenceVisible = !referenceVisible
                is CameraAction.ChangeOpacity -> opacity = action.opacity
            }
        })
    }
}

internal fun itemRoute(item: RoomItem, signed: Boolean, review: Boolean): String {
    val mode = when {
        signed -> ItemMode.SIGNED
        review -> ItemMode.REVIEW
        else -> ItemMode.DRAFT
    }
    val reviewStatus = item.reviewStatus?.name.takeIf { review }.orEmpty()
    return "${Routes.ITEM}?$NAME=${item.name}&$PHOTOS=${item.photoCount}&$CONDITION=${item.condition.name}&$MODE=${mode.name}&$REVIEW=$reviewStatus"
}

private fun itemRoutePattern(route: String) =
    "$route?$NAME={$NAME}&$PHOTOS={$PHOTOS}&$CONDITION={$CONDITION}&$MODE={$MODE}&$REVIEW={$REVIEW}"

private fun itemArguments() = listOf(
    navArgument(NAME) {
        type = NavType.IntType
        defaultValue = 0
    },
    navArgument(PHOTOS) {
        type = NavType.IntType
        defaultValue = -1
    },
    navArgument(CONDITION) { defaultValue = "" },
    navArgument(MODE) { defaultValue = "" },
    navArgument(REVIEW) { defaultValue = "" },
)

private fun itemFromArguments(entry: NavBackStackEntry, sample: ItemUiState): ItemUiState {
    val arguments = entry.arguments ?: return sample
    val name = arguments.getInt(NAME).takeIf { it != 0 } ?: return sample
    val condition = ItemCondition.entries.firstOrNull { it.name == arguments.getString(CONDITION) }
    val review = ReviewStatus.entries.firstOrNull { it.name == arguments.getString(REVIEW) }
    val photoCount = arguments.getInt(PHOTOS).takeIf { it >= 0 } ?: sample.photoCount
    return sample.copy(
        name = name,
        condition = condition ?: sample.condition,
        photoCount = photoCount,
        timestamp = sample.timestamp.takeIf { name == sample.name && photoCount > 0 },
        description = sample.description.takeIf { name == sample.name },
        log = if (name == sample.name) sample.log else emptyList(),
        reviewStatus = if (sample.signed) sample.reviewStatus else review ?: sample.reviewStatus,
    )
}

private fun NavGraphBuilder.itemDestination(route: String, navController: NavHostController) {
    composable(itemRoutePattern(route), arguments = itemArguments()) { entry ->
        val sample = when {
            route == Routes.ITEM_DISPUTE_OWNER -> ItemPreviewData.Disputed
            entry.arguments?.getString(MODE) == ItemMode.SIGNED.name -> ItemPreviewData.Signed
            entry.arguments?.getString(MODE) == ItemMode.DRAFT.name -> ItemPreviewData.Draft
            else -> ItemPreviewData.TenantReview
        }
        val initial = itemFromArguments(entry, sample)
        var selected by rememberSaveable { mutableStateOf(initial.condition) }
        var photoIndex by rememberSaveable { mutableIntStateOf(initial.photoIndex) }
        ItemScreen(initial.copy(condition = selected, photoIndex = photoIndex), { action ->
            when (action) {
                ItemAction.Back, ItemAction.Confirm, ItemAction.KeepCondition, ItemAction.AcceptRevision -> navController.popBackStack()
                ItemAction.Share, ItemAction.Reply, ItemAction.Delete -> Unit
                ItemAction.NextPhoto -> if (initial.photoCount > 1) {
                    photoIndex = (photoIndex + 1) % initial.photoCount
                }
                ItemAction.Dispute -> navController.navigate(
                    "${Routes.DISPUTE_FORM}?$NAME=${initial.name}&$PHOTOS=${initial.photoCount}&$CONDITION=${selected.name}",
                )
                ItemAction.ReportProblem -> navController.navigate(Routes.AI_PICK_ITEM)
                ItemAction.AddPhoto -> navController.navigate(Routes.CAMERA)
                is ItemAction.SelectCondition -> selected = action.condition
            }
        })
    }
}

private fun NavGraphBuilder.disputeDestination(navController: NavHostController) {
    composable(itemRoutePattern(Routes.DISPUTE_FORM), arguments = itemArguments()) { entry ->
        val sample = DisputePreviewData.form()
        val item = itemFromArguments(entry, sample.item)
        val initial = if (item.name == sample.item.name) {
            sample.copy(item = item)
        } else {
            sample.copy(item = item, photos = emptyList(), comment = "", suggestedCondition = null)
        }

        var condition by rememberSaveable { mutableStateOf(initial.suggestedCondition) }
        var comment by rememberSaveable { mutableStateOf(initial.comment) }
        val addedPhotos by remember(entry) { entry.savedStateHandle.getStateFlow(ATTACHMENT_COUNT, 0) }.collectAsState()
        val photos = DisputePreviewData.attachmentTimes.take((initial.photos.size + addedPhotos).coerceAtMost(initial.maxPhotos))
        DisputeScreen(initial.copy(suggestedCondition = condition, comment = comment, photos = photos), { action ->
            when (action) {
                DisputeAction.Dismiss, DisputeAction.Send -> navController.popBackStack()
                DisputeAction.AddPhoto -> navController.navigate("${Routes.CAMERA}?$ATTACHMENT=true")
                is DisputeAction.SelectCondition -> condition = action.condition
                is DisputeAction.EditComment -> comment = action.text
            }
        })
    }
}
