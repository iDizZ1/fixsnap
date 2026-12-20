from dataclasses import dataclass, field

from app.integrations.otp.base import DeliveryOutcome, DeliveryResult
from app.modules.auth.config import AuthSettings


@dataclass(frozen=True)
class DemoOtpProvider:
    """Локальная имитация; ACCEPTED не означает отправку или доставку SMS."""

    name = "demo"
    settings: AuthSettings = field(repr=False)

    def send_code(
        self, phone: str, code: str, *, ttl_seconds: int, timeout_seconds: float,
    ) -> DeliveryResult:
        if not self.settings.allows_demo_recipient(phone):
            return DeliveryResult(DeliveryOutcome.REJECTED)
        if ttl_seconds <= 0 or code not in (
            *self.settings.demo_code_pair("login"), *self.settings.demo_code_pair("signature"),
        ):
            return DeliveryResult(DeliveryOutcome.REJECTED)
        return DeliveryResult(DeliveryOutcome.ACCEPTED)
