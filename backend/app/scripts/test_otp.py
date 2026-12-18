"""Одноразовое чтение тестовой доставки оператором стенда."""

import argparse
import sys

from pydantic import ValidationError

from app.integrations.otp.mailbox import TestMailboxProvider
from app.modules.auth.config import AuthSettings

__test__ = False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    read = commands.add_parser("read")
    read.add_argument("--alias", required=True)
    args = parser.parse_args()

    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("Чтение OTP доступно только в интерактивном терминале.", file=sys.stderr)
        return 1

    try:
        settings = AuthSettings()
        if settings.otp_provider != "test_mailbox" or settings.test_mailbox_root is None:
            raise ValueError("Тестовая доставка не включена")
        mailbox = TestMailboxProvider(settings.test_mailbox_root, settings.test_mailbox_aliases)
        mailbox.check_directory()
        message = mailbox.read_latest(args.alias)
    except (ValidationError, OSError, ValueError, TypeError):
        print("Тестовая доставка недоступна.", file=sys.stderr)
        return 1
    if message is None:
        print("Действующего сообщения нет.", file=sys.stderr)
        return 1
    print(message.code, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
