package com.example.fixsnap.domain.model

/** Единый словарь статусов. Подписи для UI — в strings.xml, не здесь. См. docs/design/DELTAS.md. */

enum class Role { OWNER, TENANT }            // UI: «Владелец» / «Арендатор»

/** Статус договора; определяет главную кнопку на карточке объекта (кадр n03k). */
enum class ContractStatus {
    DRAFT_INVENTORY, NO_TENANT, INVENTORY_READY, UNDER_REVIEW, HAS_DISPUTES,
    READY_TO_SIGN, ACTIVE, CHECKOUT_WINDOW, CHECKOUT_ACT_PENDING, ARCHIVED,
}

/** Состояние предмета. */
enum class ItemCondition { EXCELLENT, GOOD, WORN, DAMAGED, NOT_WORKING, MISSING }

/** Статус согласования пункта описи. DISPUTED — открытый спор, DISAGREEMENT — зафиксированное «Разногласие». */
enum class ReviewStatus { PENDING, CONFIRMED, DISPUTED, DISAGREEMENT, ADDED_BY_TENANT }

/** Разметка изменения при сравнении «до/после». FALSE_POSITIVE в UI подписан «Ошибка AI». */
enum class ChangeVerdict { NATURAL_WEAR, DAMAGE, FIXED_EARLIER, FALSE_POSITIVE }

enum class ActStatus { DRAFT, IN_REVIEW, AWAITING_SIGNATURE, SIGNED, SIGNED_WITH_DISAGREEMENTS }

enum class RequestStatus { NEW, WITH_OWNER, IN_PROGRESS, RESOLVED, REJECTED }

enum class RepairDifficulty { EASY, MEDIUM, HARD, PRO_ONLY }
