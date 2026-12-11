from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgres://citeguard:citeguard@localhost:5432/citeguard"
    database_admin_url: str = ""
    django_secret_key: str = ""
    api_auth_token: SecretStr = SecretStr("")
    debug: bool = False
    allowed_hosts: str = "localhost,127.0.0.1"
    llm_provider: str = "fake"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: SecretStr = SecretStr("")
    llm_chat_model: str = "gpt-4o-mini"
    llm_grader_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    max_concurrency: int = 4
    max_tokens_per_run: int = 28000
    max_cost_usd: float = 0.20
    rate_limit_research_per_minute: int = 60
    rate_limit_ingest_per_minute: int = 10
    corpus_root: str = "corpus"


settings = Settings()
