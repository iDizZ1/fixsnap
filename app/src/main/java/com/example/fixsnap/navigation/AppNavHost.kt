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
import androidx.compose.runtime.mutableIntStateOf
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
import com.example.fixsnap.feature.property.OwnerMenuOption
import com.example.fixsnap.feature.property.PropertyAction
import com.example.fixsnap.feature.property.PropertyPreviewData
import com.example.fixsnap.feature.property.PropertyPrimaryAction
import com.example.fixsnap.feature.property.PropertyRoomBadge
import com.example.fixsnap.feature.property.PropertyScreen
import com.example.fixsnap.feature.property.PropertyTab
import com.example.fixsnap.feature.property.PropertyUiState
import com.example.fixsnap.feature.room.RoomAction
import com.example.fixsnap.feature.room.RoomPreviewData
import com.example.fixsnap.feature.room.RoomScreen
import com.example.fixsnap.feature.room.RoomUiState
import androidx.navigation.NavType
import androidx.navigation.navArgument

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
        propertyDestination(Routes.PROPERTY, PropertyPreviewData.Active, navController)
        propertyDestination(Routes.PROPERTY_DRAFT, PropertyPreviewData.Draft, navController)
        propertyDestination(Routes.PROPERTY_HISTORY, PropertyPreviewData.Checkout, navController)
        propertyDestination(Routes.OWNER_MENU_SHEET, PropertyPreviewData.OwnerMenu, navController)
        val statusesWithDedicatedRoutes = setOf(ContractStatus.ACTIVE, ContractStatus.DRAFT_INVENTORY, ContractStatus.CHECKOUT_WINDOW)
        ContractStatus.entries.filterNot(statusesWithDedicatedRoutes::contains).forEach { status ->
            propertyDestination(
                Routes.propertyStatus(status),
                PropertyPreviewData.forStatus(status),
                navController,
            )
        }
        roomDestination(Routes.ROOM, RoomPreviewData.Inventory, navController)
        roomDestination(Routes.ROOM_TENANT_CHECK, RoomPreviewData.TenantReview, navController)
        roomDestination(Routes.ROOM_EMPTY_MENU, RoomPreviewData.Empty, navController)
        roomDestination(Routes.ROOM_SIGNED, RoomPreviewData.Signed, navController)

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
                    ContractStatus.CHECKOUT_WINDOW -> Routes.PROPERTY_HISTORY
                    ContractStatus.ACTIVE -> Routes.PROPERTY
                    else -> Routes.propertyStatus(action.status)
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

private fun NavGraphBuilder.propertyDestination(
    route: String,
    sample: PropertyUiState,
    navController: NavHostController,
) {
    composable(route) {
        var ownerMenuOpen by rememberSaveable { mutableStateOf(sample.ownerMenuOpen) }
        var tab by rememberSaveable { mutableStateOf(sample.activeTab) }
        PropertyScreen(sample.copy(activeTab = tab, ownerMenuOpen = ownerMenuOpen), { action ->
            val destination = when (action) {
                PropertyAction.Back -> {
                    navController.popBackStack()
                    null
                }
                PropertyAction.Share, PropertyAction.AddRoom -> null
                PropertyAction.OpenOwnerMenu -> {
                    ownerMenuOpen = true
                    null
                }
                PropertyAction.CloseOwnerMenu -> {
                    ownerMenuOpen = false
                    null
                }
                PropertyAction.InviteTenant -> Routes.INVITE_TENANT
                is PropertyAction.SelectTab -> when (action.tab) {
                    PropertyTab.ACTS -> Routes.ACTS_HOME
                    PropertyTab.REQUESTS -> Routes.REQUESTS_LIST
                    PropertyTab.INVENTORY, PropertyTab.HISTORY -> {
                        tab = action.tab
                        null
                    }
                }
                is PropertyAction.OpenRoom -> {
                    val roomRoute = when {
                        sample.inventorySigned -> Routes.ROOM_SIGNED
                        sample.role == Role.TENANT && sample.status == ContractStatus.UNDER_REVIEW -> Routes.ROOM_TENANT_CHECK
                        action.room.badge == PropertyRoomBadge.NoPhotos -> Routes.ROOM_EMPTY_MENU
                        else -> Routes.ROOM
                    }
                    Routes.room(roomRoute, action.room.name)
                }
                is PropertyAction.Primary -> when (action.action) {
                    PropertyPrimaryAction.CONTINUE_INVENTORY -> sample.rooms
                        .firstOrNull { it.badge == PropertyRoomBadge.NoPhotos }
                        ?.let { Routes.room(Routes.ROOM_EMPTY_MENU, it.name) } ?: Routes.CAMERA
                    PropertyPrimaryAction.INVITE_TENANT -> Routes.INVITE_TENANT
                    PropertyPrimaryAction.REVIEW_INVENTORY -> Routes.ROOM_TENANT_CHECK
                    PropertyPrimaryAction.RESOLVE_DISPUTES -> Routes.ITEM_DISPUTE_OWNER
                    PropertyPrimaryAction.SIGN_CHECKIN, PropertyPrimaryAction.OPEN_CHECKOUT_ACT -> Routes.ACT_WAITING_SIGNATURE
                    PropertyPrimaryAction.COMPARE -> Routes.COMPARE_OWNER
                    PropertyPrimaryAction.REPORT_PROBLEM -> Routes.AI_PICK_ITEM
                    PropertyPrimaryAction.START_CHECKOUT -> Routes.CAMERA_INSPECTION_BEFORE
                    PropertyPrimaryAction.WAIT_FOR_OWNER, PropertyPrimaryAction.SEND_FOR_REVIEW,
                    PropertyPrimaryAction.REMIND_TENANT, PropertyPrimaryAction.DOWNLOAD_CHECKOUT_ACT -> null
                }
                is PropertyAction.OwnerMenu -> {
                    ownerMenuOpen = false
                    when (action.option) {
                        OwnerMenuOption.EDIT -> Routes.NEW_PROPERTY_ADDRESS
                        OwnerMenuOption.REQUEST_INSPECTION -> Routes.INSPECTION_REQUEST
                        OwnerMenuOption.NEW_CONTRACT -> Routes.NEW_PROPERTY_CONTRACT
                        OwnerMenuOption.DELETE_DRAFT -> null
                    }
                }
            }
            if (destination != null) navController.navigate(destination)
        })
    }
}

private fun NavGraphBuilder.roomDestination(
    route: String,
    sample: RoomUiState,
    navController: NavHostController,
) {
    composable(
        route = "$route?room={room}",
        arguments = listOf(navArgument("room") {
            type = NavType.IntType
            defaultValue = 0
        }),
    ) { entry ->
        val room = entry.arguments?.getInt("room")?.takeIf { it != 0 }
        val state = if (room == null) sample else sample.copy(name = room, menuExpanded = false)
        var menuExpanded by rememberSaveable { mutableStateOf(state.menuExpanded) }
        var deleteConfirmationOpen by rememberSaveable { mutableStateOf(value = false) }
        var selectedPhoto by rememberSaveable { mutableIntStateOf(state.overview?.selectedPhoto ?: 0) }
        RoomScreen(
            state.copy(
                overview = state.overview?.copy(selectedPhoto = selectedPhoto),
                menuExpanded = menuExpanded,
                deleteConfirmationOpen = deleteConfirmationOpen,
            ),
            { action ->
                val destination = when (action) {
                    RoomAction.Back -> {
                        navController.popBackStack()
                        null
                    }
                    RoomAction.OpenMenu -> {
                        menuExpanded = true
                        null
                    }
                    RoomAction.CloseMenu, RoomAction.Rename -> {
                        menuExpanded = false
                        null
                    }
                    RoomAction.AskDelete -> {
                        menuExpanded = false
                        deleteConfirmationOpen = true
                        null
                    }
                    RoomAction.CancelDelete, RoomAction.Delete -> {
                        deleteConfirmationOpen = false
                        null
                    }
                    RoomAction.CaptureOverview, RoomAction.AddItem -> Routes.CAMERA
                    RoomAction.ConfirmAll -> null
                    RoomAction.Camera -> Routes.CAMERA_ACTION_SHEET
                    is RoomAction.OpenItem -> Routes.ITEM
                    is RoomAction.SelectPhoto -> {
                        selectedPhoto = action.index
                        null
                    }
                    is RoomAction.Tab -> when (action.tab) {
                        BottomTab.PROPERTIES -> if (navController.popBackStack(Routes.PROPERTIES, false)) null else Routes.PROPERTIES
                        BottomTab.ACTS -> Routes.ACTS_HOME
                        BottomTab.AI -> Routes.AI_HOME
                        BottomTab.PROFILE -> Routes.PROFILE
                    }
                }
                if (destination != null) navController.navigate(destination)
            },
        )
    }
}
