package com.example.fixsnap.navigation

import com.example.fixsnap.domain.model.ContractStatus

object Routes {
    // G0 · Фундамент: компоненты и сервисные состояния
    const val ERRORS_OFFLINE = "n15d"

    // G1 · Онбординг и вход
    const val ONBOARDING = "01"
    const val ONBOARDING_SLIDE_2 = "n01b"
    const val ONBOARDING_SLIDE_3 = "n01c"
    const val PHONE_LOGIN = "n01d"
    const val SMS_CODE = "n01e"
    const val NAME = "n01f"
    const val INVITE_CODE = "invite-code"
    const val INVITE_CODE_EXPIRED = "n01g"
    const val PERMISSIONS = "n01h"

    // G2 · Мои объекты и навигация
    const val PROPERTIES = "02"
    const val CAMERA_ACTION_SHEET = "na1"
    const val PROPERTIES_STATUSES = "n02b"
    const val PROPERTIES_EMPTY = "n15a"

    // G3 · Карточка объекта и комната
    const val PROPERTY = "03"
    const val ROOM = "04"
    const val PROPERTY_DRAFT = "n03b"
    const val PROPERTY_HISTORY = "n03c"
    const val OWNER_MENU_SHEET = "n03d"
    const val ROOM_TENANT_CHECK = "n04b"
    const val ROOM_EMPTY_MENU = "n04c"
    const val ROOM_SIGNED = "n04d"

    internal fun propertyStatus(status: ContractStatus) = "property/${status.name}"
    internal fun room(route: String, name: Int) = "$route?room=$name"

    // G4 · Камера и карточка предмета
    const val CAMERA = "05"
    const val ITEM = "06"
    const val CAMERA_QUALITY_CHECK = "n05b"
    const val CAMERA_AI_SUGGESTION = "n05c"
    const val ITEM_DISPUTE_OWNER = "n06b"
    const val DISPUTE_FORM = "n06c"
    const val CAMERA_INSPECTION_BEFORE = "n14c"

    // G5 · AI-помощник по ремонту
    const val AI_ANSWER_OLD = "07"
    const val AI_HOME = "na3"
    const val AI_PICK_ITEM = "n07a"
    const val AI_ANSWER = "n07b"
    const val AI_DANGER = "n07c"
    const val AI_CLARIFY = "n07d"
    const val REPAIR_STEP = "n07e"
    const val AI_UNRECOGNIZED = "n07f"
    const val LOADING_AI_ANALYSIS = "n15b"

    // G6 · Сравнение «до/после» и осмотры
    const val COMPARE_OLD = "08"
    const val COMPARE_OWNER = "n08b"
    const val COMPARE_TENANT = "n08c"
    const val INSPECTION_REPORT = "n08d"
    const val INSPECTION_REQUEST = "n14a"
    const val INSPECTION_TASK = "n14b"
    const val LOADING_COMPARE = "n15c"

    // G7 · Акты и подписание
    const val ACT_OLD = "09"
    const val ACTS_HOME = "na2"
    const val ACT_WAITING_SIGNATURE = "n09b"
    const val ACT_SIGNED_DISAGREEMENTS = "n09c"
    const val GARDEN_CHECKIN = "garden-checkin"
    const val TENANT_INVENTORY = "tenant-inventory"
    const val ACT_CHECKIN_SIGNED = "n09d"
    const val SIGN_INVALID_SMS = "n15e"
    const val SIGN_CONFIRM = "n15f"

    // G8 · Заявки, уведомления, профиль
    const val REQUESTS_LIST = "n10a"
    const val REQUEST_DETAIL_OWNER = "n10b"
    const val REQUEST_DETAIL_REPAIR = "n10c"

    internal fun repairPhoto(crack: Boolean) = "$CAMERA?repair=${if (crack) 2 else 1}"
    internal fun repairResult(crack: Boolean) = "$REQUEST_DETAIL_REPAIR?crack=$crack"
    const val NOTIFICATIONS = "n12"
    const val PROFILE = "n13"

    // G9 · Новый объект и приглашение
    const val NEW_PROPERTY_ADDRESS = "n11a"
    const val NEW_PROPERTY_ROOMS = "n11b"
    const val NEW_PROPERTY_CONTRACT = "n11c"
    const val INVITE_TENANT = "n11d"
}
