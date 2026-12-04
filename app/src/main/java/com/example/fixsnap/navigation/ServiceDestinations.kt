package com.example.fixsnap.navigation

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
import com.example.fixsnap.feature.notifications.NotificationEvent
import com.example.fixsnap.feature.notifications.NotificationsAction
import com.example.fixsnap.feature.notifications.NotificationsPreviewData
import com.example.fixsnap.feature.notifications.NotificationsScreen
import com.example.fixsnap.feature.profile.ProfileAction
import com.example.fixsnap.feature.profile.ProfilePreviewData
import com.example.fixsnap.feature.profile.ProfileScreen
import com.example.fixsnap.feature.property.PropertyTab
import com.example.fixsnap.feature.requests.RequestDetailAction
import com.example.fixsnap.feature.requests.RequestDetailAction.Tap
import com.example.fixsnap.feature.requests.RequestDetailContent
import com.example.fixsnap.feature.requests.RequestDetailPreviewData
import com.example.fixsnap.feature.requests.RequestDetailScreen
import com.example.fixsnap.feature.requests.RequestSample
import com.example.fixsnap.feature.requests.RequestsListAction
import com.example.fixsnap.feature.requests.RequestsListPreviewData
import com.example.fixsnap.feature.requests.RequestsListScreen
import com.example.fixsnap.domain.model.ContractStatus

internal fun NavGraphBuilder.g8Destinations(navController: NavHostController) {
    requestsListDestination(navController)
    requestDetailDestinations(navController)
    notificationsDestination(navController)
    profileDestination(navController)
}

internal fun urgentRequestRoute() = "${Routes.REQUEST_DETAIL_OWNER}?outlet=true"

private fun NavGraphBuilder.requestsListDestination(navController: NavHostController) {
    composable(Routes.REQUESTS_LIST) {
        val sample = RequestsListPreviewData.Open
        var filter by rememberSaveable { mutableStateOf(sample.filter) }
        RequestsListScreen(sample.copy(filter = filter), { action ->
            val route = when (action) {
                RequestsListAction.Back -> {
                    navController.popBackStack()
                    null
                }
                RequestsListAction.More -> Routes.OWNER_MENU_SHEET
                RequestsListAction.ReportProblem -> Routes.AI_PICK_ITEM
                is RequestsListAction.SelectFilter -> {
                    filter = action.filter
                    null
                }
                is RequestsListAction.SelectTab -> when (action.tab) {
                    PropertyTab.INVENTORY -> if (navController.popBackStack(Routes.PROPERTY, false)) null else Routes.PROPERTY
                    PropertyTab.ACTS -> Routes.ACTS_HOME
                    PropertyTab.REQUESTS -> null
                    PropertyTab.HISTORY -> Routes.PROPERTY_HISTORY
                }
                is RequestsListAction.Open -> when (action.sample) {
                    RequestSample.OUTLET -> urgentRequestRoute()
                    RequestSample.LEAK -> Routes.REQUEST_DETAIL_OWNER
                    RequestSample.CRACK -> Routes.REQUEST_DETAIL_REPAIR
                }
            }
            if (route != null) navController.navigate(route) { launchSingleTop = true }
        })
    }
}

private fun NavGraphBuilder.requestDetailDestinations(navController: NavHostController) {
    composable(
        "${Routes.REQUEST_DETAIL_OWNER}?outlet={outlet}",
        arguments = listOf(navArgument("outlet") {
            type = NavType.BoolType
            defaultValue = false
        }),
    ) { entry ->
        val sample = if (entry.arguments?.getBoolean("outlet") == true) RequestDetailPreviewData.Outlet else RequestDetailPreviewData.OwnerReply
        val content = sample.content as RequestDetailContent.Owner
        var photo by rememberSaveable { mutableIntStateOf(content.selectedPhoto) }
        var comment by rememberSaveable { mutableStateOf(content.comment) }
        RequestDetailScreen(sample.copy(content = content.copy(selectedPhoto = photo, comment = comment)), { action ->
            when (action) {
                Tap.BACK -> navController.popBackStack()
                Tap.NEXT_PHOTO -> if (content.photos.isNotEmpty()) photo = (photo + 1) % content.photos.size
                Tap.INSTRUCTION -> navController.navigate(Routes.REPAIR_STEP)
                is RequestDetailAction.EditComment -> comment = action.text
                else -> Unit
            }
        })
    }

    composable(
        "${Routes.REQUEST_DETAIL_REPAIR}?crack={crack}",
        arguments = listOf(navArgument("crack") { type = NavType.BoolType; defaultValue = true }),
    ) { entry ->
        val crack = entry.arguments?.getBoolean("crack") != false
        val sample = if (crack) RequestDetailPreviewData.Repair else RequestDetailPreviewData.SiphonRepair
        val content = sample.content as RequestDetailContent.Repair
        var helpful by rememberSaveable { mutableStateOf(content.helpful) }
        RequestDetailScreen(sample.copy(content = content.copy(helpful = helpful)), { action ->
            when (action) {
                Tap.BACK -> navController.popBackStack()
                Tap.ADD_PHOTO, Tap.RETAKE -> navController.navigate(Routes.repairPhoto(crack))
                Tap.INSTRUCTION -> navController.navigate("${Routes.REPAIR_STEP}?example=${if (crack) "CRACK" else "SIPHON"}&step=0")
                Tap.CONFIRM_REPAIR, Tap.CANCEL -> navController.popBackStack()
                is RequestDetailAction.Feedback -> helpful = action.helpful
                else -> Unit
            }
        })
    }
}

private fun NavGraphBuilder.notificationsDestination(navController: NavHostController) {
    composable(Routes.NOTIFICATIONS) {
        val sample = NotificationsPreviewData.Inbox
        var unreadNames by rememberSaveable { mutableStateOf(sample.unread.map { it.name }.toTypedArray()) }
        val unread = NotificationEvent.entries.filterTo(mutableSetOf()) { it.name in unreadNames }
        NotificationsScreen(sample.copy(unread = unread), { action ->
            when (action) {
                NotificationsAction.Back -> navController.popBackStack()
                NotificationsAction.MarkAllRead -> unreadNames = emptyArray()
                is NotificationsAction.Open -> {
                    unreadNames = unreadNames.filterNot { it == action.event.name }.toTypedArray()
                    navController.navigate(when (action.event) {
                        NotificationEvent.OUTLET -> urgentRequestRoute()
                        NotificationEvent.COMPARE -> Routes.COMPARE_OLD
                        NotificationEvent.CHECKOUT -> Routes.PROPERTY_HISTORY
                        NotificationEvent.CHECK_IN -> Routes.GARDEN_CHECKIN
                        NotificationEvent.REPLY -> Routes.REQUESTS_LIST
                        NotificationEvent.LEAK -> Routes.REQUEST_DETAIL_OWNER
                        NotificationEvent.INSPECTION -> Routes.INSPECTION_TASK
                        NotificationEvent.INVITE -> Routes.propertyStatus(ContractStatus.UNDER_REVIEW)
                        NotificationEvent.INVENTORY -> Routes.TENANT_INVENTORY
                    })
                }
            }
        })
    }
}

private fun NavGraphBuilder.profileDestination(navController: NavHostController) {
    composable(Routes.PROFILE) {
        val sample = ProfilePreviewData.Sample
        var push by rememberSaveable { mutableStateOf(sample.pushEnabled) }
        var email by rememberSaveable { mutableStateOf(sample.emailEnabled) }
        var geotag by rememberSaveable { mutableStateOf(sample.geotagEnabled) }
        ProfileScreen(sample.copy(pushEnabled = push, emailEnabled = email, geotagEnabled = geotag), { action ->
            val route = when (action) {
                is ProfileAction.Toggle -> {
                    when (action.preference) {
                        ProfileAction.Preference.PUSH -> push = action.enabled
                        ProfileAction.Preference.EMAIL -> email = action.enabled
                        ProfileAction.Preference.GEOTAG -> geotag = action.enabled
                    }
                    null
                }
                is ProfileAction.Tab -> {
                    navController.selectTab(action.tab)
                    null
                }
                ProfileAction.Tap.CAMERA -> Routes.CAMERA_ACTION_SHEET
                ProfileAction.Tap.SIGN_OUT -> {
                    navController.navigate(Routes.ONBOARDING) { popUpTo(navController.graph.id) }
                    null
                }
                is ProfileAction.Tap -> null
            }
            if (route != null) navController.navigate(route) { launchSingleTop = true }
        })
    }
}
