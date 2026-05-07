import os
from pathlib import Path


DEFAULT_SECRET_KEY = "change-this-secret-before-production"
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"


def load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if line.startswith("export "):
            line = line[7:].strip()

        key, separator, value = line.partition("=")
        if not separator:
            continue

        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]

        os.environ.setdefault(key, value)


load_env_file(ENV_FILE)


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
        configured_origins = parse_csv(os.getenv("CORS_ALLOW_ORIGINS"))
        if configured_origins:
            self.cors_allow_origins = configured_origins
        elif self.app_env == "development":
            self.cors_allow_origins = ["http://127.0.0.1:8000", "http://localhost:8000"]
        else:
            self.cors_allow_origins = []
        self.auto_create_tables = parse_bool(os.getenv("AUTO_CREATE_TABLES"), True)
        self.seed_demo_data_on_startup = parse_bool(os.getenv("SEED_DEMO_DATA_ON_STARTUP"), False)

    @property
    def is_production(self) -> bool:
        return self.app_env == "production" or bool(os.getenv("RAILWAY_ENVIRONMENT"))


settings = Settings()
