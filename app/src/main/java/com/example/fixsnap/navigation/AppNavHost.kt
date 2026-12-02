package com.example.fixsnap.navigation

import androidx.annotation.StringRes
import com.example.fixsnap.domain.model.ContractStatus
import com.example.fixsnap.feature.properties.CameraTask
import com.example.fixsnap.feature.properties.PropertiesAction
import com.example.fixsnap.feature.properties.PropertiesPreviewData
import com.example.fixsnap.feature.properties.PropertiesScreen
import com.example.fixsnap.feature.properties.PropertiesUiState
import com.example.fixsnap.feature.properties.PropertyAlert
import com.example.fixsnap.ui.components.BottomTab
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.feature.onboarding.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.example.fixsnap.feature.errors.ErrorsScreen
import com.example.fixsnap.feature.errors.ErrorsPreviewData
import com.example.fixsnap.R
import com.example.fixsnap.ui.components.PlaceholderScreen

@Composable
fun AppNavHost(
    modifier: Modifier = Modifier,
    navController: NavHostController = rememberNavController(),
    startDestination: String = Routes.ONBOARDING
) {
    var role by rememberSaveable { mutableStateOf(Role.OWNER) }
    val samplePhone = PhoneLoginPreviewData.sample()
    var phone by rememberSaveable { mutableStateOf(samplePhone.phone) }

    NavHost(
        navController = navController,
        startDestination = startDestination,
        modifier = modifier
    ) {
        // G0 · Фундамент: компоненты и сервисные состояния
        composable(Routes.ERRORS_OFFLINE) {
            ErrorsScreen(state = ErrorsPreviewData.defaultState(), onAction = {})
        }

        // G1 · Онбординг и вход
        val slides = listOf(
            Routes.ONBOARDING to OnboardingPreviewData.inventory,
            Routes.ONBOARDING_SLIDE_2 to OnboardingPreviewData.repair,
            Routes.ONBOARDING_SLIDE_3 to OnboardingPreviewData.signatures,
        )
        slides.forEachIndexed { index, (route, sample) ->
            composable(route) {
                OnboardingScreen(sample.copy(role = role), { action ->
                    when (action) {
                        is OnboardingAction.SelectRole -> role = action.role
                        OnboardingAction.Continue -> navController.navigate(slides.getOrNull(index + 1)?.first ?: Routes.PHONE_LOGIN)
                        OnboardingAction.Skip, OnboardingAction.Login -> navController.navigate(Routes.PHONE_LOGIN)
                    }
                })
            }
        }
        composable(Routes.PHONE_LOGIN) {
            var consent by rememberSaveable { mutableStateOf(samplePhone.consent) }
            PhoneLoginScreen(PhoneLoginUiState(phone, consent), { action ->
                when (action) {
                    PhoneLoginAction.Back -> navController.popBackStack()
                    PhoneLoginAction.ToggleConsent -> consent = !consent
                    PhoneLoginAction.GetCode -> navController.navigate(Routes.SMS_CODE)
                    is PhoneLoginAction.Key -> {
                        val digits = phone.filter(Char::isDigit)
                        val next = action.digit?.let { (digits + it).take(10) } ?: digits.dropLast(1)
                        phone = buildString {
                            next.forEachIndexed { i, digit ->
                                when (i) {
                                    3 -> append(' ')
                                    6, 8 -> append('-')
                                }
                                append(digit)
                            }
                        }
                    }
                }
            })
        }
        composable(Routes.SMS_CODE) {
            val sample = SmsCodePreviewData.sample()
            var code by rememberSaveable { mutableStateOf(sample.code) }
            SmsCodeScreen(SmsCodeUiState(code, stringResource(R.string.onboarding_sms_sent, phone)), { action ->
                when (action) {
                    SmsCodeAction.Back, SmsCodeAction.EditPhone -> navController.popBackStack()
                    is SmsCodeAction.Key -> {
                        val next = action.digit?.let { code + it } ?: code.dropLast(1)
                        if (next.length == 6) navController.navigate(Routes.NAME) else code = next
                    }
                }
            })
        }
        composable(Routes.NAME) {
            val sample = NamePreviewData.sample()
            var first by rememberSaveable { mutableStateOf(sample.firstName) }
            var last by rememberSaveable { mutableStateOf(sample.lastName) }
            NameScreen(NameUiState(first, last, role), { action ->
                when (action) {
                    NameAction.Back -> navController.popBackStack()
                    NameAction.Continue -> navController.navigate(Routes.PERMISSIONS)
                    is NameAction.FirstName -> first = action.value
                    is NameAction.LastName -> last = action.value
                }
            })
        }
        composable(Routes.INVITE_CODE_EXPIRED) {
            InviteCodeScreen(InviteCodePreviewData.sample(), { action ->
                if (action == InviteCodeAction.Back) navController.popBackStack()
            })
        }
        composable(Routes.PERMISSIONS) {
            PermissionsScreen(PermissionsPreviewData.sample(), {
                navController.navigate(if (role == Role.TENANT) Routes.INVITE_CODE_EXPIRED else Routes.NEW_PROPERTY_ADDRESS)
            })
        }

        // G2 · Мои объекты и навигация
        propertiesDestination(Routes.PROPERTIES, PropertiesPreviewData.Home, navController)
        propertiesDestination(Routes.CAMERA_ACTION_SHEET, PropertiesPreviewData.Camera, navController)
        propertiesDestination(Routes.PROPERTIES_STATUSES, PropertiesPreviewData.Catalog, navController)
        propertiesDestination(Routes.PROPERTIES_EMPTY, PropertiesPreviewData.Empty, navController)

        // G3 · Карточка объекта и комната
        placeholder(Routes.PROPERTY, R.string.navigation_property)
        placeholder(Routes.ROOM, R.string.navigation_room)
        placeholder(Routes.PROPERTY_DRAFT, R.string.navigation_property_draft)
        placeholder(Routes.PROPERTY_HISTORY, R.string.navigation_property_history)
        placeholder(Routes.OWNER_MENU_SHEET, R.string.navigation_owner_menu_sheet)
        placeholder(Routes.ROOM_TENANT_CHECK, R.string.navigation_room_tenant_check)
        placeholder(Routes.ROOM_EMPTY_MENU, R.string.navigation_room_empty_menu)
        placeholder(Routes.ROOM_SIGNED, R.string.navigation_room_signed)

        // G4 · Камера и карточка предмета
        placeholder(Routes.CAMERA, R.string.navigation_camera)
        placeholder(Routes.ITEM, R.string.navigation_item)
        placeholder(Routes.CAMERA_QUALITY_CHECK, R.string.navigation_camera_quality_check)
        placeholder(Routes.CAMERA_AI_SUGGESTION, R.string.navigation_camera_ai_suggestion)
        placeholder(Routes.ITEM_DISPUTE_OWNER, R.string.navigation_item_dispute_owner)
        placeholder(Routes.DISPUTE_FORM, R.string.navigation_dispute_form)
        placeholder(Routes.CAMERA_INSPECTION_BEFORE, R.string.navigation_camera_inspection_before)

        // G5 · AI-помощник по ремонту
        placeholder(Routes.AI_ANSWER_OLD, R.string.navigation_ai_answer_old)
        placeholder(Routes.AI_HOME, R.string.navigation_ai_home)
        placeholder(Routes.AI_PICK_ITEM, R.string.navigation_ai_pick_item)
        placeholder(Routes.AI_ANSWER, R.string.navigation_ai_answer)
        placeholder(Routes.AI_DANGER, R.string.navigation_ai_danger)
        placeholder(Routes.AI_CLARIFY, R.string.navigation_ai_clarify)
        placeholder(Routes.REPAIR_STEP, R.string.navigation_repair_step)
        placeholder(Routes.AI_UNRECOGNIZED, R.string.navigation_ai_unrecognized)
        placeholder(Routes.LOADING_AI_ANALYSIS, R.string.navigation_loading_ai_analysis)

        // G6 · Сравнение «до/после» и осмотры
        placeholder(Routes.COMPARE_OLD, R.string.navigation_compare_old)
        placeholder(Routes.COMPARE_OWNER, R.string.navigation_compare_owner)
        placeholder(Routes.COMPARE_TENANT, R.string.navigation_compare_tenant)
        placeholder(Routes.INSPECTION_REPORT, R.string.navigation_inspection_report)
        placeholder(Routes.INSPECTION_REQUEST, R.string.navigation_inspection_request)
        placeholder(Routes.INSPECTION_TASK, R.string.navigation_inspection_task)
        placeholder(Routes.LOADING_COMPARE, R.string.navigation_loading_compare)

        // G7 · Акты и подписание
        placeholder(Routes.ACT_OLD, R.string.navigation_act_old)
        placeholder(Routes.ACTS_HOME, R.string.navigation_acts_home)
        placeholder(Routes.ACT_WAITING_SIGNATURE, R.string.navigation_act_waiting_signature)
        placeholder(Routes.ACT_SIGNED_DISAGREEMENTS, R.string.navigation_act_signed_disagreements)
        placeholder(Routes.ACT_CHECKIN_SIGNED, R.string.navigation_act_checkin_signed)
        placeholder(Routes.SIGN_INVALID_SMS, R.string.navigation_sign_invalid_sms)
        placeholder(Routes.SIGN_CONFIRM, R.string.navigation_sign_confirm)

        // G8 · Заявки, уведомления, профиль
        placeholder(Routes.REQUESTS_LIST, R.string.navigation_requests_list)
        placeholder(Routes.REQUEST_DETAIL_OWNER, R.string.navigation_request_detail_owner)
        placeholder(Routes.REQUEST_DETAIL_REPAIR, R.string.navigation_request_detail_repair)
        placeholder(Routes.NOTIFICATIONS, R.string.navigation_notifications)
        placeholder(Routes.PROFILE, R.string.navigation_profile)

        // G9 · Новый объект и приглашение
        placeholder(Routes.NEW_PROPERTY_ADDRESS, R.string.navigation_new_property_address)
        placeholder(Routes.NEW_PROPERTY_ROOMS, R.string.navigation_new_property_rooms)
        placeholder(Routes.NEW_PROPERTY_CONTRACT, R.string.navigation_new_property_contract)
        placeholder(Routes.INVITE_TENANT, R.string.navigation_invite_tenant)
    }
}

private fun NavGraphBuilder.placeholder(route: String, @StringRes name: Int) {
    composable(route) { PlaceholderScreen(name = stringResource(name)) }
}

private fun NavGraphBuilder.propertiesDestination(
    route: String,
    sample: PropertiesUiState,
    navController: NavHostController,
) {
    composable(route) {
        var filter by rememberSaveable { mutableStateOf(sample.filter) }
        var archiveExpanded by rememberSaveable { mutableStateOf(sample.archiveExpanded) }
        var cameraOpen by rememberSaveable { mutableStateOf(sample.cameraOpen) }

        PropertiesScreen(sample.copy(filter = filter, archiveExpanded = archiveExpanded, cameraOpen = cameraOpen), { action ->
            val destination = when (action) {
                is PropertiesAction.Filter -> {
                    filter = action.role
                    null
                }
                PropertiesAction.Archive -> {
                    archiveExpanded = !archiveExpanded
                    null
                }
                PropertiesAction.Camera -> {
                    cameraOpen = true
                    null
                }
                PropertiesAction.CloseCamera -> {
                    if (route == Routes.CAMERA_ACTION_SHEET) {
                        if (!navController.popBackStack()) cameraOpen = false
                    } else {
                        cameraOpen = false
                    }
                    null
                }
                PropertiesAction.Notifications -> Routes.NOTIFICATIONS
                PropertiesAction.ShowCatalog -> Routes.PROPERTIES_STATUSES
                PropertiesAction.Add -> Routes.NEW_PROPERTY_ADDRESS
                PropertiesAction.Invite -> Routes.INVITE_CODE_EXPIRED
                is PropertiesAction.Open -> when (action.status) {
                    ContractStatus.DRAFT_INVENTORY -> Routes.PROPERTY_DRAFT
                    ContractStatus.ARCHIVED -> Routes.PROPERTY_HISTORY
                    else -> Routes.PROPERTY
                }
                is PropertiesAction.Tab -> when (action.tab) {
                    BottomTab.PROPERTIES -> null
                    BottomTab.ACTS -> Routes.ACTS_HOME
                    BottomTab.AI -> Routes.AI_HOME
                    BottomTab.PROFILE -> Routes.PROFILE
                }
                is PropertiesAction.Alert -> when (action.alert) {
                    PropertyAlert.CHANGES -> Routes.COMPARE_OWNER
                    PropertyAlert.LEAK, PropertyAlert.URGENT -> Routes.REQUEST_DETAIL_OWNER
                    PropertyAlert.SIGNATURE -> Routes.ACT_WAITING_SIGNATURE
                    PropertyAlert.DISPUTES -> Routes.ITEM_DISPUTE_OWNER
                    PropertyAlert.INSPECTION -> Routes.INSPECTION_TASK
                }
                is PropertiesAction.Capture -> {
                    cameraOpen = false
                    when (action.task) {
                        CameraTask.PROBLEM -> Routes.AI_PICK_ITEM
                        CameraTask.INVENTORY -> Routes.PROPERTY_DRAFT
                        CameraTask.INSPECTION -> Routes.INSPECTION_TASK
                    }
                }
            }
            if (destination != null) navController.navigate(destination)
        })
    }
}
