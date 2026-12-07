from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class DeliveryOutcome(StrEnum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class DeliveryResult:
    outcome: DeliveryOutcome
    provider_request_id: str | None = None


class OtpProvider(Protocol):
    name: str

    def send_code(
        self, phone: str, code: str, *, ttl_seconds: int, timeout_seconds: float,
    ) -> DeliveryResult:
        """Передаёт код провайдеру в пределах таймаута и сообщает результат."""
