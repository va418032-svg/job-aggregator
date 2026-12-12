from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]

DEFAULT_QUERIES = [
    "python",
    "django",
    "fastapi",
    "java",
    "spring",
    "javascript",
    "typescript",
    "react",
    "node.js",
    "php",
    "laravel",
    "c++",
    "c#",
    ".net",
    "golang",
    "rust",
    "backend",
    "frontend",
    "fullstack",
    "devops",
    "kubernetes",
    "docker",
    "linux",
    "sql",
    "postgresql",
    "mongodb",
    "data science",
    "machine learning",
    "аналитик данных",
    "тестировщик",
    "qa",
    "android",
    "ios",
    "1с",
    "системный администратор",
    "инженер данных",
]


class Settings(BaseSettings):
    app_name: str = "Job Aggregator"
    debug: bool = False
    database_url: str = "sqlite+aiosqlite:///./data/jobs.db"
    cors_origins: str = "*"
    parse_queries: str = ",".join(DEFAULT_QUERIES)
    parse_limit: int = 100
    parse_interval_hours: int = 6
    http_timeout: float = 30.0
    user_agent: str = "JobAggregator/1.0 (+https://github.com/va418032-svg/job-aggregator)"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def query_list(self) -> list[str]:
        return [query.strip() for query in self.parse_queries.split(",") if query.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
