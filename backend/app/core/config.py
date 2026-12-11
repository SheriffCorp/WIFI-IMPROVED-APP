from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite:///./wifiapp.db"
    SECRET_KEY: str
    ENCRYPTION_KEY: str
    LEGACY_ENCRYPTION_KEY: str = ""
    ENVIRONMENT: str = "development"
    BOOTSTRAP_ADMIN_USERNAME: str = "admin"
    BOOTSTRAP_ADMIN_PASSWORD: str = ""
    BOOTSTRAP_ADMIN_EMAIL: str = ""
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHAT_ID: str = ""
    PING_INTERVAL_SECONDS: int = 60
    UPLOAD_DIR: str = "./uploads"
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Platform Email (Resend HTTPS API recommended on Render, or SMTP fallback)
    RESEND_API_KEY: str = ""
    FROM_EMAIL: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    APP_BASE_URL: str = "http://localhost:8000"

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("SECRET_KEY must contain at least 32 characters")
        return value

    @field_validator("BOOTSTRAP_ADMIN_PASSWORD")
    @classmethod
    def validate_bootstrap_password(cls, value: str) -> str:
        if value and len(value) < 12:
            raise ValueError("BOOTSTRAP_ADMIN_PASSWORD must contain at least 12 characters")
        return value

    @field_validator("APP_BASE_URL")
    @classmethod
    def validate_app_base_url(cls, value: str, info) -> str:
        environment = info.data.get("ENVIRONMENT", "development").lower()
        if environment == "production" and (
            not value or value.rstrip("/").lower() in {"http://localhost:8000", "http://localhost"}
        ):
            raise ValueError("APP_BASE_URL must be configured for production")
        return value.rstrip("/")

settings = Settings()
