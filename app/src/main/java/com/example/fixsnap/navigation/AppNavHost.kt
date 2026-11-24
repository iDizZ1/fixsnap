package com.example.fixsnap.navigation

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.example.fixsnap.feature.errors.ErrorsPreviewData
import com.example.fixsnap.feature.errors.ErrorsScreen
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
            ErrorsScreen(
                state = ErrorsPreviewData.Default,
                onAction = {},
            )
        }

        // G1 · Онбординг и вход
        composable(Routes.ONBOARDING) { PlaceholderScreen("01 · Онбординг и выбор роли") }
        composable(Routes.ONBOARDING_SLIDE_2) { PlaceholderScreen("n01b · Онбординг: слайд 2") }
        composable(Routes.ONBOARDING_SLIDE_3) { PlaceholderScreen("n01c · Онбординг: слайд 3") }
        composable(Routes.PHONE_LOGIN) { PlaceholderScreen("n01d · Вход по телефону") }
        composable(Routes.SMS_CODE) { PlaceholderScreen("n01e · Код из SMS") }
        composable(Routes.NAME) { PlaceholderScreen("n01f · ФИО") }
        composable(Routes.INVITE_CODE_EXPIRED) { PlaceholderScreen("n01g · Код приглашения: устарел") }
        composable(Routes.PERMISSIONS) { PlaceholderScreen("n01h · Доступ к камере и геопозиции") }

        // G2 · Мои объекты и навигация
        composable(Routes.PROPERTIES) { PlaceholderScreen("02 · Мои объекты") }
        composable(Routes.CAMERA_ACTION_SHEET) { PlaceholderScreen("na1 · Меню кнопки камеры") }
        composable(Routes.PROPERTIES_STATUSES) { PlaceholderScreen("n02b · Мои объекты: статусы и роли") }
        composable(Routes.PROPERTIES_EMPTY) { PlaceholderScreen("n15a · Пусто: нет объектов") }

        // G3 · Карточка объекта и комната
        composable(Routes.PROPERTY) { PlaceholderScreen("03 · Объект: комнаты и акты") }
        composable(Routes.ROOM) { PlaceholderScreen("04 · Комната: опись предметов") }
        composable(Routes.PROPERTY_DRAFT) { PlaceholderScreen("n03b · Объект: черновик") }
        composable(Routes.PROPERTY_HISTORY) { PlaceholderScreen("n03c · Объект: история, выезд") }
        composable(Routes.OWNER_MENU_SHEET) { PlaceholderScreen("n03d · Объект: меню владельца") }
        composable(Routes.ROOM_TENANT_CHECK) { PlaceholderScreen("n04b · Комната: проверка арендатором") }
        composable(Routes.ROOM_EMPTY_MENU) { PlaceholderScreen("n04c · Комната: пустая, меню") }
        composable(Routes.ROOM_SIGNED) { PlaceholderScreen("n04d · Комната: после подписи") }

        // G4 · Камера и карточка предмета
        composable(Routes.CAMERA) { PlaceholderScreen("05 · Фотофиксация с таймстампом") }
        composable(Routes.ITEM) { PlaceholderScreen("06 · Карточка предмета") }
        composable(Routes.CAMERA_QUALITY_CHECK) { PlaceholderScreen("n05b · Камера: проверка качества") }
        composable(Routes.CAMERA_AI_SUGGESTION) { PlaceholderScreen("n05c · Камера: предложение AI") }
        composable(Routes.ITEM_DISPUTE_OWNER) { PlaceholderScreen("n06b · Предмет: владелец при споре") }
        composable(Routes.DISPUTE_FORM) { PlaceholderScreen("n06c · Предмет: форма «Оспорить»") }
        composable(Routes.CAMERA_INSPECTION_BEFORE) { PlaceholderScreen("n14c · Осмотр: камера с фото «до»") }

        // G5 · AI-помощник по ремонту
        composable(Routes.AI_ANSWER_OLD) { PlaceholderScreen("07 · AI-помощник по ремонту (старая версия)") }
        composable(Routes.AI_HOME) { PlaceholderScreen("na3 · Вкладка «AI»") }
        composable(Routes.AI_PICK_ITEM) { PlaceholderScreen("n07a · AI: выбор предмета") }
        composable(Routes.AI_ANSWER) { PlaceholderScreen("n07b · AI: ответ и три действия") }
        composable(Routes.AI_DANGER) { PlaceholderScreen("n07c · AI: опасный случай") }
        composable(Routes.AI_CLARIFY) { PlaceholderScreen("n07d · AI: уточняющий вопрос") }
        composable(Routes.REPAIR_STEP) { PlaceholderScreen("n07e · AI: «Починю сам», шаг") }
        composable(Routes.AI_UNRECOGNIZED) { PlaceholderScreen("n07f · AI: не удалось распознать") }
        composable(Routes.LOADING_AI_ANALYSIS) { PlaceholderScreen("n15b · Загрузка: анализ AI") }

        // G6 · Сравнение «до/после» и осмотры
        composable(Routes.COMPARE_OLD) { PlaceholderScreen("08 · AI-сравнение «до / после» (старая версия)") }
        composable(Routes.COMPARE_OWNER) { PlaceholderScreen("n08b · Сравнение: разметка владельца") }
        composable(Routes.COMPARE_TENANT) { PlaceholderScreen("n08c · Сравнение: ответ арендатора") }
        composable(Routes.INSPECTION_REPORT) { PlaceholderScreen("n08d · Отчёт промежуточного осмотра") }
        composable(Routes.INSPECTION_REQUEST) { PlaceholderScreen("n14a · Осмотр: запрос владельца") }
        composable(Routes.INSPECTION_TASK) { PlaceholderScreen("n14b · Осмотр: задание арендатору") }
        composable(Routes.LOADING_COMPARE) { PlaceholderScreen("n15c · Загрузка: сравнение") }

        // G7 · Акты и подписание
        composable(Routes.ACT_OLD) { PlaceholderScreen("09 · Акт и подписание (старая версия)") }
        composable(Routes.ACTS_HOME) { PlaceholderScreen("na2 · Вкладка «Акты»") }
        composable(Routes.ACT_WAITING_SIGNATURE) { PlaceholderScreen("n09b · Акт: ждёт второй подписи") }
        composable(Routes.ACT_SIGNED_DISAGREEMENTS) { PlaceholderScreen("n09c · Акт: подписан с разногласиями") }
        composable(Routes.ACT_CHECKIN_SIGNED) { PlaceholderScreen("n09d · Акт заселения: подписан") }
        composable(Routes.SIGN_INVALID_SMS) { PlaceholderScreen("n15e · Подписание: неверный SMS-код") }
        composable(Routes.SIGN_CONFIRM) { PlaceholderScreen("n15f · Подтверждение подписи") }

        // G8 · Заявки, уведомления, профиль
        composable(Routes.REQUESTS_LIST) { PlaceholderScreen("n10a · Заявки: список") }
        composable(Routes.REQUEST_DETAIL_OWNER) { PlaceholderScreen("n10b · Заявка: ответ владельца") }
        composable(Routes.REQUEST_DETAIL_REPAIR) { PlaceholderScreen("n10c · Заявка: ремонт арендатором") }
        composable(Routes.NOTIFICATIONS) { PlaceholderScreen("n12 · Уведомления") }
        composable(Routes.PROFILE) { PlaceholderScreen("n13 · Профиль") }

        // G9 · Новый объект и приглашение
        composable(Routes.NEW_PROPERTY_ADDRESS) { PlaceholderScreen("n11a · Новый объект: адрес") }
        composable(Routes.NEW_PROPERTY_ROOMS) { PlaceholderScreen("n11b · Новый объект: комнаты") }
        composable(Routes.NEW_PROPERTY_CONTRACT) { PlaceholderScreen("n11c · Новый объект: договор") }
        composable(Routes.INVITE_TENANT) { PlaceholderScreen("n11d · Приглашение арендатора") }
    }
}
