from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "WingLabs AI LMS"
    ENV: str = "development"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/winglabs"

    SECRET_KEY: str = "change-me"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    GOOGLE_CLIENT_ID: str = ""

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = ""
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30
    PASSWORD_RESET_URL: str = "http://localhost:3000/reset-password"

    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    DEFAULT_TIMEZONE: str = "Asia/Karachi"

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

    # --- Points ---
    POINTS_PER_PAGE: int = 2              # +2 for every NEW page read
    COURSE_COMPLETION_BONUS: int = 20     # one-off bonus when every page of a course is read
    QUIZ_POINTS_PER_CORRECT: int = 1
    PROJECT_POINTS_MAX: int = 20          # a 100/100 project review earns this many points

    # --- Unity simulation ---
    # Shared secret the Unity game sends in the X-API-Key header. Set it in .env (empty = endpoints refuse all calls).
    SIM_API_KEY: str = ""

    # --- Quiz ---
    QUIZ_QUESTIONS_PER_TEST: int = 5
    QUESTION_BATCH_SIZE: int = 10         # how many MCQs one Gemini call generates

    # --- Protection for the (free) Gemini key ---
    AI_CALLS_PER_MINUTE: int = 12         # per user, on /ai/* endpoints

    # --- Certificates ---
    CERT_ISSUER_NAME: str = "WingLabs AI LMS"
    # Signers live in assets/certificates/signers.json

    # {code} is replaced with the certificate code (printed as a QR code on the PDF).
    CERT_VERIFY_URL: str = "http://localhost:8000/api/v1/certificates/verify/{code}"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
