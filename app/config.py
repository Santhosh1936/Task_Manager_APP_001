import os


DEFAULT_SECRET_KEY = "change-this-secret-before-production"


def parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def parse_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings:
    def __init__(self) -> None:
        self.app_env = os.getenv("APP_ENV", "development").strip().lower()
        self.port = int(os.getenv("PORT", "8000"))
        self.secret_key = os.getenv("SECRET_KEY", DEFAULT_SECRET_KEY)
        self.access_token_expire_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
        self.database_url = os.getenv("DATABASE_URL", "sqlite:///./task_manager.db")
        self.cors_allow_origins = parse_csv(os.getenv("CORS_ALLOW_ORIGINS")) or ["*"]
        self.auto_create_tables = parse_bool(os.getenv("AUTO_CREATE_TABLES"), True)
        self.seed_demo_data_on_startup = parse_bool(os.getenv("SEED_DEMO_DATA_ON_STARTUP"), False)

    @property
    def is_production(self) -> bool:
        return self.app_env == "production" or bool(os.getenv("RAILWAY_ENVIRONMENT"))


settings = Settings()
