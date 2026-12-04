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
import com.example.fixsnap.feature.acts.SignConfirmAction
import com.example.fixsnap.feature.acts.SignConfirmPreviewData
import com.example.fixsnap.feature.acts.SignConfirmScreen
import com.example.fixsnap.ui.components.BottomTab

internal fun NavGraphBuilder.actDestinations(navController: NavHostController) {
    composable(Routes.ACTS_HOME) {
        val sample = ActsPreviewData.Home
        var selectedProperty by rememberSaveable { mutableStateOf(sample.selectedProperty) }
        ActsScreen(sample.copy(selectedProperty = selectedProperty), { action ->
            val destination = when (action) {
                is ActsAction.SelectProperty -> {
                    selectedProperty = action.property
                    null
                }
                is ActsAction.Open -> when (action.act.title) {
                    R.string.acts_return_number -> Routes.ACT_WAITING_SIGNATURE
                    R.string.acts_inspection -> Routes.INSPECTION_REPORT
                    R.string.acts_checkin_forest -> "${Routes.ACT_CHECKIN_SIGNED}?disagreements=true"
                    else -> null
                }
                is ActsAction.Tab -> when (action.tab) {
                    BottomTab.PROPERTIES -> if (navController.popBackStack(Routes.PROPERTIES, false)) null else Routes.PROPERTIES
                    BottomTab.ACTS -> null
                    BottomTab.AI -> Routes.AI_HOME
                    BottomTab.PROFILE -> Routes.PROFILE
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

    composable(Routes.SIGN_CONFIRM) {
        SignConfirmScreen(SignConfirmPreviewData.Confirmation, { action ->
            when (action) {
                SignConfirmAction.Back -> navController.popBackStack()
                SignConfirmAction.RequestCode -> navController.navigate(Routes.SIGN_INVALID_SMS) {
                    popUpTo(Routes.SIGN_CONFIRM) { inclusive = true }
                }
                SignConfirmAction.ToggleAccepted, is SignConfirmAction.Key -> Unit
            }
        })
    }
    composable(Routes.SIGN_INVALID_SMS) {
        val sample = SignConfirmPreviewData.InvalidCode
        var accepted by rememberSaveable { mutableStateOf(sample.accepted) }
        var digits by rememberSaveable { mutableStateOf(sample.digits) }
        var invalid by rememberSaveable { mutableStateOf(sample.invalid) }
        SignConfirmScreen(sample.copy(accepted = accepted, digits = digits, invalid = invalid), { action ->
            when (action) {
                SignConfirmAction.Back -> navController.popBackStack()
                SignConfirmAction.ToggleAccepted -> accepted = !accepted
                is SignConfirmAction.Key -> {
                    val next = action.digit?.let { (digits + it).take(sample.digits.length) } ?: digits.dropLast(1)
                    if (digits != next) {
                        digits = next
                        invalid = false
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
