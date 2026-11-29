"""App settings, read from environment variables / .env (12-factor style)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    anthropic_api_key: str = ""
    llm_model: str = "claude-opus-5-5"
    llm_effort: str = "medium"  # low | medium | high: how hard the model thinks
    use_fake_llm: bool = False  # True = no API calls (tests, offline practice)
    database_url: str = "postgresql+psycopg://kyc:kyc@localhost:5432/kyc"
    # RAG (Stage 3). Empty qdrant_url = embedded local Qdrant stored in qdrant_path.
    qdrant_url: str = ""
    qdrant_path: str = "data/qdrant"
    embedder: str = "hash"  # "fastembed" (real semantic model) or "hash" (offline, tests)


settings = Settings()
