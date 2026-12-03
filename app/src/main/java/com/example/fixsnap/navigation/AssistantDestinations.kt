package com.example.fixsnap.navigation

import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.composable
import androidx.navigation.navArgument
import com.example.fixsnap.R
import com.example.fixsnap.feature.assistant.AiAnswerAction
import com.example.fixsnap.feature.assistant.AiAnswerPreviewData
import com.example.fixsnap.feature.assistant.AiAnswerScreen
import com.example.fixsnap.feature.assistant.AiAnswerUiState
import com.example.fixsnap.feature.assistant.AiClarifyAction
import com.example.fixsnap.feature.assistant.AiClarifyPreviewData
import com.example.fixsnap.feature.assistant.AiClarifyScreen
import com.example.fixsnap.feature.assistant.AiConsultationExample
import com.example.fixsnap.feature.assistant.AiHomeAction
import com.example.fixsnap.feature.assistant.AiHomePreviewData
import com.example.fixsnap.feature.assistant.AiHomeScreen
import com.example.fixsnap.feature.assistant.AiPickItemAction
import com.example.fixsnap.feature.assistant.AiPickItemPreviewData
import com.example.fixsnap.feature.assistant.AiPickItemScreen
import com.example.fixsnap.feature.assistant.RepairStepAction
import com.example.fixsnap.feature.assistant.RepairStepPreviewData
import com.example.fixsnap.feature.assistant.RepairStepScreen
import com.example.fixsnap.feature.assistant.RepairStepUiState
import com.example.fixsnap.feature.camera.CameraAction
import com.example.fixsnap.feature.camera.CameraDetection
import com.example.fixsnap.feature.camera.CameraPreviewData
import com.example.fixsnap.feature.camera.CameraScene
import com.example.fixsnap.feature.camera.CameraScreen
import com.example.fixsnap.ui.components.BottomTab
import kotlin.time.Duration.Companion.seconds
import kotlinx.coroutines.delay

private const val HISTORY = "history"
private const val EXAMPLE = "example"
private const val ROOM = "room"
private const val SUBJECT = "subject"
private const val STEP = "step"
private const val ASSISTANT_CAPTURE = "assistant/capture"

private enum class ConsultationInput(val destination: String) {
    SIPHON(Routes.AI_CLARIFY),
    OUTLET(Routes.AI_DANGER),
    UNRECOGNIZED(Routes.AI_UNRECOGNIZED),
}

internal fun NavGraphBuilder.assistantDestinations(navController: NavHostController) {
    homeDestination(navController)
    pickItemDestination(navController)
    assistantCaptureDestination(navController)
    analysisDestination(navController)
    clarifyDestination(navController)
    answerDestination(Routes.AI_ANSWER_OLD, AiAnswerPreviewData.Crack, navController)
    answerDestination(Routes.AI_ANSWER, AiAnswerPreviewData.Siphon, navController)
    answerDestination(Routes.AI_DANGER, AiAnswerPreviewData.Danger, navController)
    answerDestination(Routes.AI_UNRECOGNIZED, AiAnswerPreviewData.Unrecognized, navController)
    repairDestination(navController)
}

private fun NavGraphBuilder.homeDestination(navController: NavHostController) {
    composable(
        "${Routes.AI_HOME}?$HISTORY={$HISTORY}",
        arguments = listOf(navArgument(HISTORY) {
            type = NavType.BoolType
            defaultValue = false
        }),
    ) { entry ->
        var historyOnly by rememberSaveable { mutableStateOf(entry.arguments?.getBoolean(HISTORY) == true) }
        AiHomeScreen(AiHomePreviewData.Home.copy(historyOnly = historyOnly), { action ->
            when (action) {
                AiHomeAction.NewConsultation -> navController.navigate(Routes.AI_PICK_ITEM)
                AiHomeAction.Compare -> navController.navigate(Routes.LOADING_COMPARE)
                AiHomeAction.ShowHistory -> historyOnly = true
                AiHomeAction.Back -> {
                    if (entry.arguments?.getBoolean(HISTORY) == true) navController.popBackStack() else historyOnly = false
                }
                AiHomeAction.Camera -> navController.navigate(Routes.CAMERA_ACTION_SHEET)
                is AiHomeAction.OpenConsultation -> navController.navigate(
                    when (action.consultation) {
                        AiConsultationExample.CRACK -> Routes.AI_ANSWER_OLD
                        AiConsultationExample.SIPHON -> Routes.AI_ANSWER
                        AiConsultationExample.OUTLET -> Routes.AI_DANGER
                    },
                )
                is AiHomeAction.Tab -> when (action.tab) {
                    BottomTab.AI -> historyOnly = false
                    BottomTab.PROPERTIES -> {
                        if (!navController.popBackStack(Routes.PROPERTIES, inclusive = false)) navController.navigate(Routes.PROPERTIES)
                    }
                    BottomTab.ACTS -> navController.navigate(Routes.ACTS_HOME)
                    BottomTab.PROFILE -> navController.navigate(Routes.PROFILE)
                }
            }
        })
    }
}

private fun NavGraphBuilder.pickItemDestination(navController: NavHostController) {
    composable(Routes.AI_PICK_ITEM) {
        val sample = AiPickItemPreviewData.Pick
        var property by rememberSaveable { mutableIntStateOf(sample.selectedProperty) }
        var room by rememberSaveable { mutableIntStateOf(sample.selectedRoom) }
        var item by rememberSaveable { mutableStateOf(sample.selectedItem) }
        var propertyMenu by rememberSaveable { mutableStateOf(sample.propertyMenuOpen) }
        val state = sample.copy(selectedProperty = property, selectedRoom = room, selectedItem = item, propertyMenuOpen = propertyMenu)
        AiPickItemScreen(state, { action ->
            when (action) {
                AiPickItemAction.Back -> navController.popBackStack()
                AiPickItemAction.TogglePropertyMenu -> propertyMenu = !propertyMenu
                AiPickItemAction.ClosePropertyMenu -> propertyMenu = false
                AiPickItemAction.TakePhoto -> {
                    val subject = state.room.items.getOrNull(item ?: -1)?.name
                    if (subject != null) {
                        val example = when (subject) {
                            R.string.camera_inspection_item -> ConsultationInput.SIPHON
                            R.string.assistant_outlet -> ConsultationInput.OUTLET
                            else -> ConsultationInput.UNRECOGNIZED
                        }
                        navController.navigate(captureRoute(state.room.name, subject, example))
                    }
                }
                is AiPickItemAction.SelectProperty -> {
                    if (property != action.index) {
                        property = action.index
                        room = 0
                        item = null
                    }
                    propertyMenu = false
                }
                is AiPickItemAction.SelectRoom -> {
                    if (room != action.index) {
                        room = action.index
                        item = null
                    }
                }
                is AiPickItemAction.SelectItem -> item = action.index
            }
        })
    }
}

private fun captureRoute(room: Int, subject: Int, example: ConsultationInput) =
    "$ASSISTANT_CAPTURE/$room/$subject/${example.name}"

private fun NavGraphBuilder.assistantCaptureDestination(navController: NavHostController) {
    composable(
        "$ASSISTANT_CAPTURE/{$ROOM}/{$SUBJECT}/{$EXAMPLE}",
        arguments = listOf(
            navArgument(ROOM) { type = NavType.IntType },
            navArgument(SUBJECT) { type = NavType.IntType },
            navArgument(EXAMPLE) { type = NavType.StringType },
        ),
    ) { entry ->
        val room = entry.arguments?.getInt(ROOM) ?: R.string.property_room_kitchen
        val subject = entry.arguments?.getInt(SUBJECT) ?: R.string.camera_inspection_item
        val example = consultationInput(entry.arguments?.getString(EXAMPLE))
        val sample = CameraPreviewData.Capture
        val capture = sample.scene as CameraScene.Capture
        var flash by rememberSaveable { mutableStateOf(sample.flashEnabled) }
        val state = sample.copy(
            room = room, subject = subject, flashEnabled = flash,
            scene = capture.copy(detection = CameraDetection(subject, capture.detection.confidence)),
        )
        CameraScreen(state, { action ->
            when (action) {
                CameraAction.Close -> navController.popBackStack()
                CameraAction.ToggleFlash -> flash = !flash
                CameraAction.TakePhoto -> navController.navigate("${Routes.LOADING_AI_ANALYSIS}?$EXAMPLE=${example.name}") {
                    popUpTo(entry.destination.id) { inclusive = true }
                }
                else -> Unit
            }
        })
    }
}

private fun consultationInput(name: String?) =
    ConsultationInput.entries.firstOrNull { it.name == name } ?: ConsultationInput.SIPHON

private fun NavGraphBuilder.analysisDestination(navController: NavHostController) {
    composable(
        "${Routes.LOADING_AI_ANALYSIS}?$EXAMPLE={$EXAMPLE}",
        arguments = listOf(navArgument(EXAMPLE) { defaultValue = ConsultationInput.SIPHON.name }),
    ) { entry ->
        val example = consultationInput(entry.arguments?.getString(EXAMPLE))
        LaunchedEffect(entry) {
            delay(2.seconds)
            navController.navigate(example.destination) {
                popUpTo(entry.destination.id) { inclusive = true }
            }
        }
        AiAnswerScreen(AiAnswerPreviewData.Loading, { action ->
            when (action) {
                AiAnswerAction.Back -> navController.popBackStack()
                AiAnswerAction.History -> navController.navigate("${Routes.AI_HOME}?$HISTORY=true")
                else -> Unit
            }
        })
    }
}

private fun NavGraphBuilder.clarifyDestination(navController: NavHostController) {
    composable(Routes.AI_CLARIFY) {
        var input by rememberSaveable { mutableStateOf(AiClarifyPreviewData.Question.input) }
        AiClarifyScreen(AiClarifyPreviewData.Question.copy(input = input), { action ->
            when (action) {
                AiClarifyAction.Back -> navController.popBackStack()
                AiClarifyAction.History -> navController.navigate("${Routes.AI_HOME}?$HISTORY=true")
                AiClarifyAction.Retake -> navController.navigate(
                    captureRoute(R.string.property_room_kitchen, R.string.camera_inspection_item, ConsultationInput.SIPHON),
                )
                AiClarifyAction.SendMessage, is AiClarifyAction.Choose -> navController.navigate(Routes.AI_ANSWER)
                is AiClarifyAction.EditInput -> input = action.text
            }
        })
    }
}

private fun NavGraphBuilder.answerDestination(route: String, sample: AiAnswerUiState, navController: NavHostController) {
    composable(route) {
        var input by rememberSaveable { mutableStateOf(sample.input) }
        var useful by rememberSaveable { mutableStateOf(sample.useful) }
        AiAnswerScreen(sample.copy(input = input, useful = useful), { action ->
            when (action) {
                AiAnswerAction.Back -> navController.popBackStack()
                AiAnswerAction.History -> navController.navigate("${Routes.AI_HOME}?$HISTORY=true")
                AiAnswerAction.CopyDescription, AiAnswerAction.CallEmergency -> Unit
                AiAnswerAction.RepairMyself -> {
                    val example = if (route == Routes.AI_ANSWER_OLD) AiConsultationExample.CRACK else AiConsultationExample.SIPHON
                    navController.navigate("${Routes.REPAIR_STEP}?$EXAMPLE=${example.name}&$STEP=0")
                }
                AiAnswerAction.SendToOwner, AiAnswerAction.RecordOnly, AiAnswerAction.OpenRequest ->
                    navController.navigate(Routes.REQUEST_DETAIL_OWNER)
                AiAnswerAction.Retake -> navController.navigate(Routes.AI_PICK_ITEM)
                AiAnswerAction.SendMessage -> {
                    input = ""
                    navController.navigate(Routes.AI_CLARIFY)
                }
                is AiAnswerAction.EditInput -> input = action.text
                is AiAnswerAction.Rate -> useful = action.useful
            }
        })
    }
}

private fun NavGraphBuilder.repairDestination(navController: NavHostController) {
    composable(
        "${Routes.REPAIR_STEP}?$EXAMPLE={$EXAMPLE}&$STEP={$STEP}",
        arguments = listOf(
            navArgument(EXAMPLE) { defaultValue = AiConsultationExample.SIPHON.name },
            navArgument(STEP) {
                type = NavType.IntType
                defaultValue = 1
            },
        ),
    ) { entry ->
        val guide = if (entry.arguments?.getString(EXAMPLE) == AiConsultationExample.CRACK.name) {
            RepairStepPreviewData.CrackGuide
        } else {
            RepairStepPreviewData.SiphonGuide
        }
        var step by rememberSaveable { mutableIntStateOf((entry.arguments?.getInt(STEP) ?: 1).coerceIn(guide.steps.indices)) }
        var expanded by rememberSaveable { mutableStateOf(value = false) }
        RepairStepScreen(RepairStepUiState(guide, step, expanded), { action ->
            when (action) {
                RepairStepAction.Close -> navController.popBackStack()
                RepairStepAction.Previous -> step = (step - 1).coerceAtLeast(0)
                RepairStepAction.Next -> step = (step + 1).coerceAtMost(guide.steps.lastIndex)
                RepairStepAction.ToggleSteps -> expanded = !expanded
                RepairStepAction.TakeAfterPhoto -> navController.navigate(Routes.CAMERA)
                is RepairStepAction.SelectStep -> {
                    step = action.index
                    expanded = false
                }
            }
        })
    }
}
