from functools import lru_cache
from pathlib import Path

from pydantic import Field, PositiveInt, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: SecretStr
    database_pool_size: PositiveInt = 5
    database_max_overflow: int = Field(default=10, ge=0)
    database_pool_timeout: PositiveInt = 30

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except ArgumentError:
            raise ValueError("Некорректный DATABASE_URL") from None
        if url.drivername != "postgresql+psycopg":
            raise ValueError("DATABASE_URL должен использовать postgresql+psycopg://")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
