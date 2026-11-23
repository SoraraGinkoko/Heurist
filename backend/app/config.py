from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "MathPilot"
    # 第一阶段默认 SQLite；切换到 Postgres+pgvector 时设置 DATABASE_URL 即可，例如：
    #   postgresql+asyncpg://mathpilot:mathpilot@localhost:5432/mathpilot
    database_url: str = "sqlite+aiosqlite:///./mathpilot.db"
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
