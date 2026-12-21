from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")
    database_url: str
    secret_key: str = Field(min_length=32)
    access_token_minutes: int = 15
    sql_echo: bool = False
    graphql_introspection: bool = True
    frontend_origin: str = "http://localhost:3000"
    env: str = "development"
    admin_email: str | None = None
    admin_password: str | None = None
    ai_mode: str = "mock"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 512
    search_min_score: float = 0.15
    media_storage: str = "filesystem"

    @model_validator(mode="after")
    def production_settings_are_safe(self):
        if self.env == "production" and self.secret_key.startswith("local-"):
            raise ValueError("Set a unique SECRET_KEY before starting in production")
        if self.ai_mode not in {"mock", "live"}:
            raise ValueError("AI_MODE must be 'mock' or 'live'")
        if self.media_storage not in {"filesystem", "database"}:
            raise ValueError("MEDIA_STORAGE must be 'filesystem' or 'database'")
        if self.access_token_minutes < 1 or self.access_token_minutes > 1440:
            raise ValueError("ACCESS_TOKEN_MINUTES must be between 1 and 1440")
        return self

settings = Settings()
