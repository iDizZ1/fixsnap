from dataclasses import dataclass, field

from app.integrations.otp.base import DeliveryOutcome, DeliveryResult


@dataclass
class FakeOtpProvider:
    """Оставляет последнее сообщение в памяти тестового экземпляра."""

    name = "fake"
    last_code: str | None = field(default=None, init=False, repr=False)

    def send_code(
        self, phone: str, code: str, *, ttl_seconds: int, timeout_seconds: float,
    ) -> DeliveryResult:
        self.last_code = code
        return DeliveryResult(DeliveryOutcome.ACCEPTED)
