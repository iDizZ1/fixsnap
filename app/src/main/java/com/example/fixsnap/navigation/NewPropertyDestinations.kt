package com.example.fixsnap.navigation

import androidx.compose.runtime.getValue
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
import com.example.fixsnap.feature.newproperty.InviteTenantAction
import com.example.fixsnap.feature.newproperty.InviteTenantPreviewData
import com.example.fixsnap.feature.newproperty.InviteTenantScreen
import com.example.fixsnap.feature.newproperty.NewPropertyAddressAction
import com.example.fixsnap.feature.newproperty.NewPropertyAddressPreviewData
import com.example.fixsnap.feature.newproperty.NewPropertyAddressScreen
import com.example.fixsnap.feature.newproperty.NewPropertyContractAction
import com.example.fixsnap.feature.newproperty.NewPropertyContractPreviewData
import com.example.fixsnap.feature.newproperty.NewPropertyContractScreen
import com.example.fixsnap.feature.newproperty.NewPropertyRoom
import com.example.fixsnap.feature.newproperty.NewPropertyRoomsAction
import com.example.fixsnap.feature.newproperty.NewPropertyRoomsPreviewData
import com.example.fixsnap.feature.newproperty.NewPropertyRoomsScreen
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Locale

internal fun NavGraphBuilder.newPropertyDestinations(navController: NavHostController) {
    newPropertyAddressDestination(navController)
    newPropertyRoomsDestination(navController)
    newPropertyContractDestination(navController)
    composable(Routes.INVITE_TENANT) { entry ->
        InviteTenantScreen(InviteTenantPreviewData.Invitation, { action ->
            when (action) {
                InviteTenantAction.CLOSE -> navController.closeNewProperty()
                InviteTenantAction.START_INVENTORY -> {
                    val fromWizard = navController.newPropertyStartId() != null
                    if (fromWizard) navController.navigate(Routes.PROPERTIES) { popUpTo(navController.graph.id) }
                    navController.navigate(Routes.PROPERTY_DRAFT) {
                        if (!fromWizard) popUpTo(entry.destination.id) { inclusive = true }
                        launchSingleTop = true
                    }
                }
                InviteTenantAction.SHARE, InviteTenantAction.COPY, InviteTenantAction.RESEND -> Unit
            }
        })
    }
}

private fun NavGraphBuilder.newPropertyAddressDestination(navController: NavHostController) {
    composable(Routes.NEW_PROPERTY_ADDRESS) {
        val sample = NewPropertyAddressPreviewData.Address
        var address by rememberSaveable { mutableStateOf(sample.address) }
        var city by rememberSaveable { mutableStateOf(sample.city) }
        var area by rememberSaveable { mutableStateOf(sample.area) }
        var roomCount by rememberSaveable { mutableIntStateOf(sample.apartmentRooms) }
        var showSuggestions by rememberSaveable { mutableStateOf(sample.showSuggestions) }
        NewPropertyAddressScreen(
            sample.copy(address = address, city = city, area = area, apartmentRooms = roomCount, showSuggestions = showSuggestions),
            { action ->
                when (action) {
                    NewPropertyAddressAction.Close -> navController.closeNewProperty()
                    NewPropertyAddressAction.AddCover -> Unit
                    NewPropertyAddressAction.Next -> navController.navigate("${Routes.NEW_PROPERTY_ROOMS}?rooms=$roomCount")
                    is NewPropertyAddressAction.Address -> {
                        address = action.value
                        showSuggestions = address.isNotBlank()
                    }
                    is NewPropertyAddressAction.City -> city = action.value
                    is NewPropertyAddressAction.Area -> area = action.value
                    is NewPropertyAddressAction.Rooms -> roomCount =
                        (roomCount.toLong() + action.delta).coerceIn(1, Int.MAX_VALUE.toLong()).toInt()
                    is NewPropertyAddressAction.Pick -> {
                        address = action.suggestion.address
                        action.suggestion.city?.let { city = it }
                        showSuggestions = false
                    }
                }
            },
        )
    }
}

private fun NavGraphBuilder.newPropertyRoomsDestination(navController: NavHostController) {
    composable(
        "${Routes.NEW_PROPERTY_ROOMS}?rooms={rooms}",
        arguments = listOf(navArgument("rooms") {
            type = NavType.IntType
            defaultValue = NewPropertyAddressPreviewData.Address.apartmentRooms
        }),
    ) { entry ->
        val count = entry.arguments?.getInt("rooms") ?: NewPropertyAddressPreviewData.Address.apartmentRooms
        val template = NewPropertyRoomsPreviewData.template(count)
        val ownRoomLabel = stringResource(R.string.newproperty_custom_room)
        val templateNames = template.rooms.map { room ->
            room.label?.let { stringResource(it) }
                ?: room.number?.let { stringResource(R.string.newproperty_room_number, it) }
                ?: ownRoomLabel
        }
        var names by rememberSaveable { mutableStateOf(templateNames.toTypedArray()) }
        var selected by rememberSaveable { mutableStateOf(template.rooms.filter { it.selected }.map { it.id }.toIntArray()) }
        var editing by rememberSaveable { mutableIntStateOf(-1) }
        val rooms = names.mapIndexed { id, name ->
            val room = template.rooms.getOrNull(id) ?: NewPropertyRoom(id, R.string.newproperty_custom_room)
            val defaultName = templateNames.getOrElse(id) { ownRoomLabel }
            room.copy(
                customName = name.takeIf { id == editing || (it.isNotBlank() && it != defaultName) },
                selected = id in selected,
            )
        }
        NewPropertyRoomsScreen(template.copy(rooms = rooms, editingRoom = editing), { action ->
            when (action) {
                NewPropertyRoomsAction.Close -> navController.closeNewProperty()
                NewPropertyRoomsAction.DoneEditing -> editing = -1
                NewPropertyRoomsAction.Next -> {
                    editing = -1
                    navController.navigate(Routes.NEW_PROPERTY_CONTRACT)
                }
                NewPropertyRoomsAction.Add -> {
                    val id = names.size
                    names += ownRoomLabel
                    selected += id
                    editing = id
                }
                is NewPropertyRoomsAction.Toggle -> {
                    val id = action.id
                    selected = if (id in selected) selected.filterNot { it == id }.toIntArray() else selected + id
                }
                is NewPropertyRoomsAction.Edit -> {
                    editing = action.id
                    if (names[editing].isBlank()) {
                        names = names.copyOf().apply { this[editing] = templateNames.getOrElse(editing) { ownRoomLabel } }
                    }
                }
                is NewPropertyRoomsAction.Rename -> names = names.copyOf().apply { this[action.id] = action.name }
            }
        })
    }
}

private fun NavGraphBuilder.newPropertyContractDestination(navController: NavHostController) {
    composable(Routes.NEW_PROPERTY_CONTRACT) {
        val sample = NewPropertyContractPreviewData.Contract
        var checkIn by rememberSaveable { mutableStateOf(sample.checkIn) }
        var checkOut by rememberSaveable { mutableStateOf(sample.checkOut) }
        var deposit by rememberSaveable { mutableStateOf(sample.deposit) }
        var fillLater by rememberSaveable { mutableStateOf(sample.fillLater) }
        val inspectionStart = if (checkOut == sample.checkOut) sample.inspectionStart else inspectionStartDate(checkOut)
        NewPropertyContractScreen(
            sample.copy(checkIn = checkIn, checkOut = checkOut, deposit = deposit, inspectionStart = inspectionStart, fillLater = fillLater),
            { action ->
                when (action) {
                    NewPropertyContractAction.Close -> navController.closeNewProperty()
                    NewPropertyContractAction.Create -> navController.navigate(Routes.INVITE_TENANT)
                    is NewPropertyContractAction.CheckIn -> checkIn = action.text
                    is NewPropertyContractAction.CheckOut -> checkOut = action.text
                    is NewPropertyContractAction.Deposit -> deposit = action.text.filter { it.isDigit() || it == ' ' }
                    is NewPropertyContractAction.FillLater -> fillLater = action.enabled
                }
            },
        )
    }
}

private fun inspectionStartDate(checkOut: String): String? {
    val format = SimpleDateFormat("dd.MM.yyyy", Locale.forLanguageTag("ru")).apply { isLenient = false }
    val date = try {
        format.parse(checkOut)
    } catch (_: java.text.ParseException) {
        null
    } ?: return null
    if (format.format(date) != checkOut) return null
    return Calendar.getInstance().apply {
        time = date
        add(Calendar.DAY_OF_MONTH, -3)
    }.time.let(format::format)
}

private fun NavHostController.newPropertyStartId(): Int? =
    try {
        getBackStackEntry(Routes.NEW_PROPERTY_ADDRESS).destination.id
    } catch (_: IllegalArgumentException) {
        null
    }

private fun NavHostController.closeNewProperty() {
    val start = newPropertyStartId()
    if (start == null) popBackStack() else popBackStack(start, inclusive = true)
}
