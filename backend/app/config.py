"""Application settings, read from the environment (or a local .env file)."""

from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: str = "postgresql+psycopg://canteengo:canteengo@localhost:5432/canteengo"
    app_origin: str = "http://localhost:5173"

    # Session cookie
    session_cookie_name: str = "cg_session"
    csrf_cookie_name: str = "cg_csrf"
    session_ttl_hours: int = 12
    cookie_secure: bool = False  # set true behind HTTPS in the pilot

    # Business timezone for hours and pickup slots
    app_timezone: str = "Asia/Manila"

    # Demo seed
    demo_password: str | None = None
    slot_interval_minutes: int = 15
    slot_capacity: int = 10

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.app_timezone)


@lru_cache
def get_settings() -> Settings:
    return Settings()
