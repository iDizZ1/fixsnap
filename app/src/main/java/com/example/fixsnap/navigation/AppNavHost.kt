package com.example.fixsnap.navigation

import com.example.fixsnap.domain.model.ContractStatus
import com.example.fixsnap.core.AppDependencies
import com.example.fixsnap.data.properties.toCardData
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.launch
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
import com.example.fixsnap.domain.model.ReviewStatus
import com.example.fixsnap.domain.model.Role
import com.example.fixsnap.feature.onboarding.*
import com.example.fixsnap.feature.newproperty.InviteTenantPreviewData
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
    startDestination: String = Routes.ONBOARDING,
    dependencies: AppDependencies? = null,
) {
    var role by rememberSaveable { mutableStateOf(Role.OWNER) }
    var returningUser by rememberSaveable { mutableStateOf(false) }
    var gardenSigned by rememberSaveable { mutableStateOf(false) }
    val samplePhone = PhoneLoginPreviewData.sample()
    var phone by rememberSaveable { mutableStateOf(samplePhone.phone) }
    var challengeId by rememberSaveable { mutableStateOf<String?>(null) }
    var phoneLoading by rememberSaveable { mutableStateOf(false) }
    var phoneError by rememberSaveable { mutableStateOf<String?>(null) }
    var codeLoading by rememberSaveable { mutableStateOf(false) }
    var codeError by rememberSaveable { mutableStateOf<String?>(null) }
    val coroutineScope = rememberCoroutineScope()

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
                        OnboardingAction.Continue, OnboardingAction.Skip, OnboardingAction.Login -> {
                            returningUser = action == OnboardingAction.Login
                            val nextSlide = slides.getOrNull(index + 1)?.first
                            navController.navigate(if (action == OnboardingAction.Continue && nextSlide != null) nextSlide else Routes.PHONE_LOGIN)
                        }
                    }
                })
            }
        }
        composable(Routes.PHONE_LOGIN) {
            var consent by rememberSaveable { mutableStateOf(samplePhone.consent) }
            PhoneLoginScreen(PhoneLoginUiState(phone, consent, phoneLoading, phoneError), { action ->
                when (action) {
                    PhoneLoginAction.Back -> navController.popBackStack()
                    PhoneLoginAction.ToggleConsent -> consent = !consent
                    PhoneLoginAction.GetCode -> {
                        if (dependencies == null) {
                            navController.navigate(Routes.SMS_CODE)
                        } else {
                            phoneLoading = true
                            phoneError = null
                            coroutineScope.launch {
                                runCatching { dependencies.authRepository.issue(phone) }
                                    .onSuccess { response ->
                                        challengeId = response.challengeId
                                        phoneLoading = false
                                        navController.navigate(Routes.SMS_CODE)
                                    }
                                    .onFailure { error ->
                                        phoneLoading = false
                                        phoneError = error.message ?: "Не удалось отправить код"
                                    }
                            }
                        }
                    }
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
            SmsCodeScreen(SmsCodeUiState(code, stringResource(R.string.onboarding_sms_sent, phone), codeLoading, codeError), { action ->
                when (action) {
                    SmsCodeAction.Back, SmsCodeAction.EditPhone -> navController.popBackStack()
                    is SmsCodeAction.Key -> {
                        val next = action.digit?.let { code + it } ?: code.dropLast(1)
                        if (next.length < 6 || dependencies == null) {
                            code = next
                            if (dependencies == null && next.length == 6) {
                                if (returningUser) navController.navigate(Routes.PROPERTIES) { popUpTo(navController.graph.id) }
                                else navController.navigate(Routes.NAME)
                            }
                        } else if (next.length == 6 && !codeLoading) {
                            code = next
                            val id = challengeId
                            if (id == null) {
                                codeError = "Сессия входа истекла"
                            } else {
                                codeLoading = true
                                codeError = null
                                coroutineScope.launch {
                                    runCatching { dependencies.authRepository.verify(id, next) }
                                        .onSuccess { response ->
                                            codeLoading = false
                                            if (response.isNewUser) navController.navigate(Routes.NAME)
                                            else navController.navigate(Routes.PROPERTIES) { popUpTo(navController.graph.id) }
                                        }
                                        .onFailure { error ->
                                            codeLoading = false
                                            codeError = error.message ?: "Неверный код"
                                        }
                                }
                            }
                        }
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
        listOf(Routes.INVITE_CODE, Routes.INVITE_CODE_EXPIRED).forEach { route ->
            composable(route) {
                val activeCode = InviteTenantPreviewData.Invitation.code
                val expiredCode = InviteCodePreviewData.expiredInput
                var expired by rememberSaveable { mutableStateOf(route == Routes.INVITE_CODE_EXPIRED) }
                var code by rememberSaveable { mutableStateOf(if (expired) InviteTenantPreviewData.Invitation.code else "") }
                var invalid by rememberSaveable { mutableStateOf(false) }
                var requested by rememberSaveable { mutableStateOf(false) }
                InviteCodeScreen(InviteCodeUiState(code, expired, invalid, requested), { action ->
                    when (action) {
                        InviteCodeAction.Back -> navController.popBackStack()
                        InviteCodeAction.RequestNew -> requested = true
                        InviteCodeAction.EnterOther -> {
                            expired = false
                            requested = false
                            code = ""
                        }
                        is InviteCodeAction.Key -> {
                            val previous = if (invalid && action.digit != null) "" else code
                            code = action.digit?.let { (previous + it).take(6) } ?: previous.dropLast(1)
                            expired = code == expiredCode
                            invalid = code.length == 6 && !expired && code != activeCode
                            if (code == activeCode) {
                                navController.navigate(Routes.PROPERTIES) {
                                    popUpTo(navController.graph.id)
                                    launchSingleTop = true
                                }
                                navController.navigate(Routes.TENANT_INVENTORY)
                            }
                        }
                    }
                })
            }
        }
        composable(Routes.PERMISSIONS) {
            PermissionsScreen(PermissionsPreviewData.sample(), {
                navController.navigate(Routes.PROPERTIES_EMPTY) { popUpTo(navController.graph.id) }
                navController.navigate(if (role == Role.TENANT) Routes.INVITE_CODE else Routes.NEW_PROPERTY_ADDRESS)
            })
        }

        // G2 · Мои объекты и навигация
        propertiesDestination(Routes.PROPERTIES, PropertiesPreviewData.Home, navController)
        propertiesDestination(Routes.CAMERA_ACTION_SHEET, PropertiesPreviewData.Camera, navController)
        propertiesDestination(Routes.PROPERTIES_STATUSES, PropertiesPreviewData.Catalog, navController)
        propertiesDestination(Routes.PROPERTIES_EMPTY, PropertiesPreviewData.Empty, navController)

        // G3 · Карточка объекта и комната
        propertyDestination(Routes.TENANT_INVENTORY, PropertyPreviewData.TenantReview, navController)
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
        g4Destinations(navController)

        // G5 · AI-помощник по ремонту
        assistantDestinations(navController)

        // G6 · Сравнение «до/после» и осмотры
        inspectionDestinations(navController)

        // G7 · Акты и подписание
        actDestinations(navController, { gardenSigned }, { gardenSigned = true })

        // G8 · Заявки, уведомления, профиль
        g8Destinations(navController)

        // G9 · Новый объект и приглашение
        newPropertyDestinations(navController)
    }
}

internal fun NavHostController.selectTab(tab: BottomTab) {
    val home = if (runCatching { getBackStackEntry(Routes.PROPERTIES_EMPTY) }.isSuccess) Routes.PROPERTIES_EMPTY else Routes.PROPERTIES
    val route = when (tab) {
        BottomTab.PROPERTIES -> home
        BottomTab.ACTS -> Routes.ACTS_HOME
        BottomTab.AI -> Routes.AI_HOME
        BottomTab.PROFILE -> Routes.PROFILE
    }
    if (currentDestination?.route?.substringBefore('?') == route) return
    if (popBackStack(route, inclusive = false)) return
    navigate(route) {
        if (runCatching { getBackStackEntry(home) }.isSuccess) popUpTo(home)
        launchSingleTop = true
    }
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
                PropertiesAction.Invite -> Routes.INVITE_CODE
                is PropertiesAction.Open -> when (action.status) {
                    ContractStatus.DRAFT_INVENTORY -> Routes.PROPERTY_DRAFT
                    ContractStatus.CHECKOUT_WINDOW -> Routes.PROPERTY_HISTORY
                    ContractStatus.ACTIVE -> Routes.PROPERTY
                    else -> Routes.propertyStatus(action.status)
                }
                is PropertiesAction.Tab -> {
                    navController.selectTab(action.tab)
                    null
                }
                is PropertiesAction.Alert -> when (action.alert) {
                    PropertyAlert.CHANGES -> Routes.COMPARE_OLD
                    PropertyAlert.LEAK -> Routes.REQUEST_DETAIL_OWNER
                    PropertyAlert.URGENT -> urgentRequestRoute()
                    PropertyAlert.SIGNATURE -> Routes.GARDEN_CHECKIN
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
                    PropertyPrimaryAction.SIGN_CHECKIN -> Routes.GARDEN_CHECKIN
                    PropertyPrimaryAction.OPEN_CHECKOUT_ACT -> Routes.ACT_WAITING_SIGNATURE
                    PropertyPrimaryAction.COMPARE -> Routes.LOADING_COMPARE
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
        val initial = if (room == null) sample else sample.copy(name = room, menuExpanded = false)
        var allConfirmed by rememberSaveable { mutableStateOf(false) }
        val state = if (!allConfirmed) initial else initial.copy(
            review = initial.review?.copy(checked = initial.itemCount),
            items = initial.items.map {
                if (it.reviewStatus == ReviewStatus.PENDING) it.copy(reviewStatus = ReviewStatus.CONFIRMED) else it
            },
        )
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
                    RoomAction.ConfirmAll -> {
                        allConfirmed = true
                        null
                    }
                    RoomAction.Camera -> Routes.CAMERA_ACTION_SHEET
                    is RoomAction.OpenItem -> itemRoute(
                        action.item, signed = state.signedOn != null, review = state.review != null,
                    )
                    is RoomAction.SelectPhoto -> {
                        selectedPhoto = action.index
                        null
                    }
                    is RoomAction.Tab -> {
                        navController.selectTab(action.tab)
                        null
                    }
                }
                if (destination != null) navController.navigate(destination)
            },
        )
    }
}
