package com.example.fixsnap.navigation

import androidx.annotation.StringRes
import androidx.compose.runtime.Composable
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
        placeholder(Routes.ONBOARDING, R.string.navigation_onboarding)
        placeholder(Routes.ONBOARDING_SLIDE_2, R.string.navigation_onboarding_slide_2)
        placeholder(Routes.ONBOARDING_SLIDE_3, R.string.navigation_onboarding_slide_3)
        placeholder(Routes.PHONE_LOGIN, R.string.navigation_phone_login)
        placeholder(Routes.SMS_CODE, R.string.navigation_sms_code)
        placeholder(Routes.NAME, R.string.navigation_name)
        placeholder(Routes.INVITE_CODE_EXPIRED, R.string.navigation_invite_code_expired)
        placeholder(Routes.PERMISSIONS, R.string.navigation_permissions)

        // G2 · Мои объекты и навигация
        placeholder(Routes.PROPERTIES, R.string.navigation_properties)
        placeholder(Routes.CAMERA_ACTION_SHEET, R.string.navigation_camera_action_sheet)
        placeholder(Routes.PROPERTIES_STATUSES, R.string.navigation_properties_statuses)
        placeholder(Routes.PROPERTIES_EMPTY, R.string.navigation_properties_empty)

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
