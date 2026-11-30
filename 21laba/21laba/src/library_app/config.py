from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Library Management API"
    database_url: str = "postgresql+psycopg://library:library@localhost:5432/library"
    secret_key: str = "CHANGE_ME_BEFORE_DEPLOYMENT_USE_A_LONG_RANDOM_SECRET"
    access_token_expire_minutes: int = 60
    default_loan_days: int = 14
    max_loan_days: int = 30
    log_level: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
