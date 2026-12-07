from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.modules.contracts.enums import ContractRole
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.properties.models import Property
from app.modules.users.models import User

IP = "192.0.2.1"
WINDOW_START = datetime(2026, 1, 1, tzinfo=UTC)
OWNER_PHONE = "+79161234501"
RECIPIENT_PHONE = "+79161234502"
OTHER_PHONE = "+79161234503"
NEW_RECIPIENT_PHONE = "+79161234504"


def seed(db: Session) -> tuple[User, User, User, Contract, Contract]:
    owner = User(phone_e164=OWNER_PHONE, phone_verified_at=WINDOW_START)
    recipient = User(phone_e164=RECIPIENT_PHONE, phone_verified_at=WINDOW_START)
    other = User(phone_e164=OTHER_PHONE, phone_verified_at=WINDOW_START)
    apartment = Property(
        manager=owner, city="Москва", address_line="Тестовый адрес", timezone="Europe/Moscow",
    )
    contract = Contract(property=apartment, created_by=owner)
    another = Contract(property=apartment, created_by=owner)
    db.add_all([
        recipient, other,
        ContractParticipant(contract=contract, user=owner, role=ContractRole.OWNER),
        ContractParticipant(contract=another, user=owner, role=ContractRole.OWNER),
    ])
    db.flush()
    return owner, recipient, other, contract, another
