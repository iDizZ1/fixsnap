package com.example.fixsnap.navigation

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.composable
import androidx.navigation.navArgument
import com.example.fixsnap.R
import com.example.fixsnap.feature.acts.ActAction
import com.example.fixsnap.feature.acts.ActPreviewData
import com.example.fixsnap.feature.acts.ActScreen
import com.example.fixsnap.feature.acts.ActUiState
import com.example.fixsnap.feature.acts.ActsAction
import com.example.fixsnap.feature.acts.ActsPreviewData
import com.example.fixsnap.feature.acts.ActsScreen
import com.example.fixsnap.feature.acts.SignConfirmUiState
import com.example.fixsnap.feature.acts.SignConfirmAction
import com.example.fixsnap.feature.acts.SignConfirmPreviewData
import com.example.fixsnap.feature.acts.SignConfirmScreen
import com.example.fixsnap.domain.model.ActStatus

internal fun NavGraphBuilder.actDestinations(
    navController: NavHostController,
    gardenSigned: () -> Boolean,
    signGarden: () -> Unit,
) {
    composable(Routes.ACTS_HOME) {
        val sample = ActsPreviewData.Home
        var selectedProperty by rememberSaveable { mutableStateOf(sample.selectedProperty) }
        val acts = if (gardenSigned()) sample.acts.map { act ->
            if (act.needsYourSignature) act.copy(status = ActStatus.SIGNED, needsYourSignature = false) else act
        } else sample.acts
        ActsScreen(sample.copy(selectedProperty = selectedProperty, acts = acts), { action ->
            val destination = when (action) {
                is ActsAction.SelectProperty -> {
                    selectedProperty = action.property
                    null
                }
                is ActsAction.Open -> when (action.act.title) {
                    R.string.acts_return_number -> Routes.ACT_WAITING_SIGNATURE
                    R.string.acts_inspection -> Routes.INSPECTION_REPORT
                    R.string.acts_checkin_forest -> "${Routes.ACT_CHECKIN_SIGNED}?disagreements=true"
                    R.string.acts_checkin_garden -> Routes.GARDEN_CHECKIN
                    R.string.act_checkin -> Routes.PROPERTY_DRAFT
                    else -> null
                }
                is ActsAction.Tab -> {
                    navController.selectTab(action.tab)
                    null
                }
                ActsAction.Camera -> Routes.CAMERA_ACTION_SHEET
            }
            if (destination != null) navController.navigate(destination) { launchSingleTop = true }
        })
    }

    actDestination(Routes.ACT_OLD, ActPreviewData.ToSign, navController)
    actDestination(Routes.ACT_WAITING_SIGNATURE, ActPreviewData.WaitingForOtherParty, navController)
    actDestination(Routes.ACT_SIGNED_DISAGREEMENTS, ActPreviewData.SignedReturn, navController)
    composable(
        "${Routes.ACT_CHECKIN_SIGNED}?disagreements={disagreements}",
        arguments = listOf(navArgument("disagreements") {
            type = NavType.BoolType
            defaultValue = false
        }),
    ) { entry ->
        val state = if (entry.arguments?.getBoolean("disagreements") == true) {
            ActPreviewData.CheckInWithDisagreements
        } else {
            ActPreviewData.SignedCheckIn
        }
        ActScreen(state, { if (it == ActAction.BACK) navController.popBackStack() })
    }

    composable(Routes.GARDEN_CHECKIN) {
        ActScreen(ActPreviewData.gardenCheckIn(gardenSigned()), { action ->
            when (action) {
                ActAction.BACK -> navController.popBackStack()
                ActAction.SIGN -> navController.navigate("${Routes.SIGN_CONFIRM}?checkin=true")
                else -> Unit
            }
        })
    }
    val checkInArgument = listOf(navArgument("checkin") { type = NavType.BoolType; defaultValue = false })
    composable("${Routes.SIGN_CONFIRM}?checkin={checkin}", checkInArgument) { entry ->
        val checkIn = entry.arguments?.getBoolean("checkin") == true
        val state = if (checkIn) SignConfirmUiState.Confirmation(ActPreviewData.gardenCheckIn(false), null)
            else SignConfirmPreviewData.Confirmation
        SignConfirmScreen(state, { action ->
            when (action) {
                SignConfirmAction.Back -> navController.popBackStack()
                SignConfirmAction.RequestCode -> navController.navigate("${Routes.SIGN_INVALID_SMS}?checkin=$checkIn") {
                    popUpTo(entry.destination.id) { inclusive = true }
                }
                else -> Unit
            }
        })
    }
    composable("${Routes.SIGN_INVALID_SMS}?checkin={checkin}", checkInArgument) { entry ->
        val checkIn = entry.arguments?.getBoolean("checkin") == true
        val sample = SignConfirmPreviewData.InvalidCode
        var accepted by rememberSaveable { mutableStateOf(false) }
        var digits by rememberSaveable { mutableStateOf("") }
        val invalid = digits.length == 6 && digits != SignConfirmPreviewData.validCode
        SignConfirmScreen(sample.copy(amounts = sample.amounts.takeUnless { checkIn }, accepted = accepted, digits = digits, invalid = invalid), { action ->
            when (action) {
                SignConfirmAction.Back -> navController.popBackStack()
                SignConfirmAction.ToggleAccepted -> accepted = !accepted
                is SignConfirmAction.Key -> if (accepted) {
                    val prefix = if (invalid && action.digit != null) "" else digits
                    digits = action.digit?.let { (prefix + it).take(6) } ?: prefix.dropLast(1)
                    if (digits == SignConfirmPreviewData.validCode) {
                        if (checkIn) {
                            signGarden()
                            navController.popBackStack(Routes.GARDEN_CHECKIN, false)
                        } else navController.navigate(Routes.ACT_SIGNED_DISAGREEMENTS) {
                            popUpTo(Routes.ACT_OLD) { inclusive = true }
                        }
                    }
                }
                SignConfirmAction.RequestCode -> Unit
            }
        })
    }
}

private fun NavGraphBuilder.actDestination(route: String, state: ActUiState, navController: NavHostController) {
    composable(route) {
        ActScreen(state, { action ->
            when (action) {
                ActAction.BACK -> navController.popBackStack()
                ActAction.SIGN -> navController.navigate(Routes.SIGN_CONFIRM)
                ActAction.DISPUTE -> navController.navigate(Routes.COMPARE_TENANT)
                ActAction.DOWNLOAD, ActAction.REMIND, ActAction.REVOKE, ActAction.SHARE -> Unit
            }
        })
    }
}
