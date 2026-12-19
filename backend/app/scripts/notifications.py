"""Постановка напоминаний и повтор задач доставки."""

import argparse
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError

from app.db.session import get_session_factory
from app.modules.notifications.config import stub_enabled
from app.modules.notifications.reminders import enqueue_due
from app.modules.notifications.worker import retry_failed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    reminders = commands.add_parser("remind-checkout", help="Поставить напоминания о выезде")
    reminders.add_argument(
        "--batch-size", type=int, default=100, choices=range(1, 501), metavar="1..500",
    )
    retry = commands.add_parser("retry", help="Повторить неудачную тестовую доставку")
    retry.add_argument("delivery_id", type=UUID)
    args = parser.parse_args()
    if args.command == "retry" and not stub_enabled():
        parser.error("Повтор доступен только при включённом локальном stub")

    factory = get_session_factory()
    try:
        if args.command == "remind-checkout":
            print(f"Создано уведомлений: {enqueue_due(factory, args.batch_size)}")
        elif not retry_failed(factory, args.delivery_id):
            print("Задача доставки не найдена среди FAILED")
            return 1
        else:
            print(f"Задача {args.delivery_id} поставлена в очередь")
    except SQLAlchemyError:
        print("Ошибка доступа к очереди уведомлений")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
