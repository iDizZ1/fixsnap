import argparse
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.modules.auth.config import AuthEnvironment, AuthSettings
from app.modules.contracts.enums import ContractRole
from app.modules.contracts.models import Contract, ContractParticipant
from app.modules.inventory.enums import ItemCondition
from app.modules.inventory.models import Inventory, InventoryItem, InventoryRoom
from app.modules.properties.models import Property
from app.modules.users.models import User

DEMO_CONTRACT_ID = UUID("92c1f5a1-f3c9-4c7b-87b6-209d77b1fc01")
DEMO_SECOND_CONTRACT_ID = UUID("92c1f5a1-f3c9-4c7b-87b6-209d77b1fc02")
DEMO_PHONES = ("+79165845001", "+79065234535")

def seed_demo(session: Session, phones: tuple[str, str] = DEMO_PHONES) -> bool:
    """Создаём два черновика одной квартиры. Существующие данные не меняем."""
    if session.get(Contract, DEMO_CONTRACT_ID) is not None:
        return False
    existing_user = session.scalar(
        select(User.id).where(User.phone_e164.in_(phones)).limit(1),
    )
    if existing_user is not None:
        raise ValueError("Демонстрационные номера уже заняты. Данные не изменены.")

    now = datetime.now(UTC)
    owner = User(phone_e164=phones[0], phone_verified_at=now, full_name="Демо Владелец")
    tenant = User(phone_e164=phones[1], phone_verified_at=now, full_name="Демо Арендатор")
    property_ = Property(
        manager=owner,
        city="Москва",
        address_line="Демонстрационный адрес, 1",
        area_m2=Decimal("45.50"),
        residential_room_count=1,
        timezone="Europe/Moscow",
    )
    contract = Contract(
        id=DEMO_CONTRACT_ID,
        property=property_,
        created_by=owner,
        starts_on=date(2026, 12, 10),
        ends_on=date(2027, 12, 10),
        deposit_minor=3_000_000,
    )
    inventory = Inventory(contract=contract)
    kitchen = InventoryRoom(inventory=inventory, name="Кухня", created_by=owner, sort_order=0)
    bedroom = InventoryRoom(inventory=inventory, name="Спальня", created_by=owner, sort_order=1)
    # Следующий договор той же квартиры получает отдельные комнаты и предметы.
    next_contract = Contract(id=DEMO_SECOND_CONTRACT_ID, property=property_, created_by=owner)
    next_inventory = Inventory(contract=next_contract)
    next_kitchen = InventoryRoom(inventory=next_inventory, name="Кухня", created_by=owner)
    session.add_all([
        owner, tenant, property_, contract, next_contract,
        ContractParticipant(contract=contract, user=owner, role=ContractRole.OWNER),
        ContractParticipant(contract=contract, user=tenant, role=ContractRole.TENANT),
        ContractParticipant(contract=next_contract, user=owner, role=ContractRole.OWNER),
        inventory, kitchen, bedroom, next_inventory, next_kitchen,
        InventoryItem(
            room=kitchen, name="Холодильник", condition=ItemCondition.GOOD,
            category="Техника", created_by=owner,
        ),
        InventoryItem(
            room=bedroom, name="Кровать", condition=ItemCondition.EXCELLENT,
            category="Мебель", created_by=owner,
        ),
        InventoryItem(
            room=next_kitchen, name="Холодильник", condition=ItemCondition.DAMAGED,
            description="Царапина на дверце", created_by=owner,
        ),
    ])
    session.flush()
    return True


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Добавление демонстрационных данных в FixSnap.")
    parser.add_argument(
        "--confirm-local", action="store_true", help="Подтвердить запуск только в локальной БД",
    )
    args = parser.parse_args(argv)
    if not args.confirm_local:
        parser.error("Для запуска укажите --confirm-local")
    url = make_url(get_settings().database_url.get_secret_value())
    # Не создаём фиктивные подтверждённые аккаунты на стенде или в рабочей БД.
    if url.host not in {"localhost", "127.0.0.1", "::1"} or url.database != "fixsnap" or url.query:
        raise SystemExit("Демо разрешено только для локальной БД fixsnap без параметров URL.")
    phones = DEMO_PHONES
    if AuthEnvironment().otp_provider == "demo":
        auth = AuthSettings()
        phones = (
            auth.demo_owner_phone.get_secret_value(),
            auth.demo_tenant_phone.get_secret_value(),
        )
    try:
        with get_session_factory().begin() as session:
            created = seed_demo(session, phones)
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    except SQLAlchemyError:
        raise SystemExit("Не удалось записать демо. Проверьте подключение и миграции.") from None
    if created:
        print("Демонстрационные данные добавлены.")
    else:
        print("Демо уже есть, данные не изменены.")
    print(f"Договоры: {DEMO_CONTRACT_ID}, {DEMO_SECOND_CONTRACT_ID}")


if __name__ == "__main__":
    main()
