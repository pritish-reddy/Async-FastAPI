from pydantic import BaseModel, ConfigDict
from pydantic_settings import BaseSettings, SettingsConfigDict


class DBEntity(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    BACKEND_CORS_ORIGINS: list[str] = []


settings = Settings()
