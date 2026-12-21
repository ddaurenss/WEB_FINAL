from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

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
    embedding_dimensions: int = 64
    search_min_score: float = 0.05

settings = Settings()
