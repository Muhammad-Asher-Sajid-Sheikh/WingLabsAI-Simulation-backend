from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "WingLabs AI LMS"
    ENV: str = "development"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/winglabs"

    SECRET_KEY: str = "change-me"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    DEFAULT_TIMEZONE: str = "Asia/Karachi"
    POINTS_PER_PAGE: int = 2

    # --- Gemini (Google AI Studio key) ---
    GEMINI_API_KEY: str = ""
    # Model names change often. Defaults are Google's "latest" aliases; run
    # `python -m scripts.check_gemini` to see which models your key can use.
    GEMINI_MODEL: str = "gemini-flash-latest"
    GEMINI_FALLBACK_MODEL: str = "gemini-flash-lite-latest"
    GEMINI_TIMEOUT_SECONDS: float = 60.0
    GEMINI_MAX_RETRIES: int = 3
    # Free tier has low requests-per-minute. Minimum seconds between Gemini calls
    # (0 = no throttling). Use ~12 when bulk-generating notes on a free key.
    GEMINI_MIN_INTERVAL_SECONDS: float = 0.0

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
