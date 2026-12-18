"""Файловая доставка для синтетических номеров на закрытом стенде."""

import json
import os
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from app.integrations.otp.base import DeliveryOutcome, DeliveryResult

if os.name == "nt":
    import msvcrt
else:
    import fcntl


@contextmanager
def _locked(root: Path, timeout: float) -> Iterator[None]:
    lock = root / ".lock"
    with os.fdopen(os.open(lock, os.O_CREAT | os.O_RDWR, 0o600), "r+b") as stream:
        deadline = time.monotonic() + timeout
        while True:
            try:
                if os.name == "nt":
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as error:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Почтовый ящик занят") from error
                time.sleep(0.01)
        yield


@dataclass(frozen=True)
class Message:
    id: str
    alias: str
    created_ns: int
    expires_ns: int
    code: str = field(repr=False)


class TestMailboxProvider:
    __test__ = False
    name = "test_mailbox"

    def __init__(self, root: Path, aliases: Mapping[str, str]) -> None:
        self.root = root
        self.aliases = {phone: alias for alias, phone in aliases.items()}

    def check_directory(self) -> None:
        stat = self.root.stat()
        if (
            not self.root.is_dir()
            or self.root.is_symlink()
            or os.name != "nt" and (stat.st_uid != os.getuid() or stat.st_mode & 0o077)
        ):
            raise OSError("Требуется приватный каталог владельца процесса API")
        with _locked(self.root, 1):
            pass

    def _live_messages(self) -> list[tuple[Path, Message]]:
        now = time.time_ns()
        live = []
        for path in self.root.glob("*.json"):
            message = Message(**json.loads(path.read_text(encoding="utf-8")))
            if message.expires_ns <= now:
                path.unlink()
            else:
                live.append((path, message))
        # Временный файл может остаться при остановке процесса между записью и replace.
        for path in self.root.glob("*.pending"):
            path.unlink()
        return live

    def send_code(
        self, phone: str, code: str, *, ttl_seconds: int, timeout_seconds: float,
    ) -> DeliveryResult:
        alias = self.aliases.get(phone)
        if alias is None:
            return DeliveryResult(DeliveryOutcome.REJECTED)
        try:
            with _locked(self.root, timeout_seconds):
                self._live_messages()
                now = time.time_ns()
                message = Message(uuid4().hex, alias, now, now + ttl_seconds * 10**9, code)
                temporary = None
                try:
                    with NamedTemporaryFile(
                        mode="w", encoding="utf-8", suffix=".pending",
                        dir=self.root, delete=False,
                    ) as stream:
                        temporary = Path(stream.name)
                        json.dump(asdict(message), stream)
                    temporary.replace(self.root / f"{message.id}.json")
                finally:
                    if temporary is not None:
                        temporary.unlink(missing_ok=True)
        except (OSError, ValueError, TypeError):
            return DeliveryResult(DeliveryOutcome.REJECTED)
        return DeliveryResult(DeliveryOutcome.ACCEPTED, message.id)

    def read_latest(self, alias: str) -> Message | None:
        if alias not in self.aliases.values():
            return None
        with _locked(self.root, 1):
            matches = [
                (path, message)
                for path, message in self._live_messages()
                if message.alias == alias
            ]
            if not matches:
                return None
            newest, message = max(matches, key=lambda pair: (pair[1].created_ns, pair[1].id))
            for path, _ in matches:
                if path != newest:
                    path.unlink()
            newest.unlink()
            return message if message.expires_ns > time.time_ns() else None

    def expire(self) -> None:
        with _locked(self.root, 1):
            self._live_messages()
