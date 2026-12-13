"""Сборка полного снимка из актуального согласованного раунда."""

import json
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.acts.exceptions import ActNotReadyError, ActRevisionConflictError
from app.modules.acts.repository import LockedContext
from app.modules.acts.security import canonical_bytes
from app.modules.contracts.enums import ContractRole
from app.modules.reviews import service as reviews
from app.modules.reviews.enums import RoundState


def require_ready(db: Session, context: LockedContext, review_id: UUID) -> None:
    contract, inventory = context.contract, context.inventory
    progress = reviews.get_review_progress(db, inventory.id)
    if not reviews.is_review_ready(progress, contract.lifecycle_status, inventory.status):
        raise ActNotReadyError()
    review = reviews.locate_round(db, inventory.id, review_id, lock=True)
    if review.state != RoundState.OPEN:
        raise ActRevisionConflictError()
    if (
        {part.role for part, _ in context.participants} != {ContractRole.OWNER, ContractRole.TENANT}
        or any(user.deactivated_at is not None for _, user in context.participants)
    ):
        raise ActNotReadyError("Оба участника договора должны быть активны")


def build_move_in_snapshot(db: Session, context: LockedContext, review_id: UUID) -> dict:
    """Вызывается под общими блокировками; PDF в дальнейшем использует этот JSON."""
    contract, inventory, property_ = context.contract, context.inventory, context.property
    if (
        contract.starts_on is None or contract.ends_on is None or contract.deposit_minor is None
        or any(not (user.full_name or "").strip() for _, user in context.participants)
    ):
        raise ActNotReadyError("Заполните условия договора и ФИО обоих участников")
    round_details = reviews.read_round(db, context.actor_id, contract.id, review_id)
    review = round_details.model_dump(mode="python")
    # Не смешиваем снимок с доступными текущему пользователю UI-командами.
    for item in review["items"]:
        item.pop("allowed_actions", None)
    snapshot = {
        "schema_version": 1,
        "kind": "MOVE_IN",
        "consent_text": "Я проверил акт и согласен, кроме отмеченных разногласий",
        "contract": {
            "id": contract.id, "starts_on": contract.starts_on, "ends_on": contract.ends_on,
            "deposit_minor": contract.deposit_minor, "currency": contract.currency,
        },
        "property": {
            "id": property_.id, "city": property_.city, "address_line": property_.address_line,
            "timezone": property_.timezone, "area_m2": property_.area_m2,
            "residential_room_count": property_.residential_room_count,
        },
        "participants": [
            {
                "user_id": part.user_id, "role": part.role, "full_name": user.full_name,
                "phone_e164": user.phone_e164, "email": user.email,
            }
            for part, user in context.participants
        ],
        "inventory_id": inventory.id,
        "inventory_revision": inventory.revision,
        "review": review,
    }
    # Сохраняем ровно то JSON-представление, которое хешируем. Полные снимки
    # комнат включают и пустые комнаты с фотографиями (read_current их теряет).
    return json.loads(canonical_bytes(snapshot))
