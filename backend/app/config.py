from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Heurist"
    # 第一阶段默认 SQLite；切换到 Postgres+pgvector 时设置 DATABASE_URL 即可，例如：
    #   postgresql+asyncpg://heurist:heurist@localhost:5432/heurist
    # 用绝对路径，避免「进程 CWD 变化」导致 SQLite 打不开库
    database_url: str = f"sqlite+aiosqlite:///{(Path(__file__).resolve().parents[1] / 'heurist.db').as_posix()}"
    cors_origins: str = "http://localhost:3000"

    # AI 模型（OpenAI 兼容协议；默认 DeepSeek，可换供应商只改这几项）
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_api_key: str = ""
    llm_model: str = "deepseek-chat"
    llm_temperature: float = 0.0
    llm_timeout: float = 180.0
    llm_max_retries: int = 2

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
