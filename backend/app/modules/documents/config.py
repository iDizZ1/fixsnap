from pydantic import PositiveInt, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_DIR


class DocumentSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DOCUMENTS_", env_file=BACKEND_DIR / ".env", extra="ignore",
        hide_input_in_errors=True, env_file_encoding="utf-8",
    )

    poll_interval_seconds: PositiveInt = 2
    lease_seconds: PositiveInt = 180
    heartbeat_seconds: PositiveInt = 20
    render_timeout_seconds: PositiveInt = 120
    max_pdf_bytes: PositiveInt = 52428800
    max_source_bytes: PositiveInt = 536870912
    max_pages: PositiveInt = 1000
    max_generation_attempts: PositiveInt = 5
    max_reconcile_attempts: PositiveInt = 8
    max_manual_retry_cycles: PositiveInt = 2
    retry_base_seconds: PositiveInt = 15
    retry_max_seconds: PositiveInt = 900
    cleanup_lease_seconds: PositiveInt = 120

    @model_validator(mode="after")
    def validate_limits(self):
        if self.heartbeat_seconds * 2 >= self.lease_seconds:
            raise ValueError("Продлевайте захват чаще половины его срока")
        if self.retry_max_seconds < self.retry_base_seconds:
            raise ValueError("Неверные границы задержки")
        return self
