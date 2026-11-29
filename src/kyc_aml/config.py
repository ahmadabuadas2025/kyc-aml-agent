"""App settings, read from environment variables / .env (12-factor style)."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"  # the web UI
    anthropic_api_key: str = ""
    llm_model: str = "claude-opus-5-5"
    judge_model: str = "claude-opus-5-5"  # evaluator model for LLM-as-judge
    llm_effort: str = "medium"  # low | medium | high: how hard the model thinks
    use_fake_llm: bool = False  # True = no API calls (tests, offline practice)
    database_url: str = "sqlite:///data/kyc.db"  # Postgres URL in .env for the real thing
    # RAG (Stage 3). Empty qdrant_url = embedded local Qdrant stored in qdrant_path.
    qdrant_url: str = ""
    qdrant_path: str = "data/qdrant"
    use_crew: bool = False  # Stage 6: add the CrewAI team inside the investigate node
    checkpoint_url: str = "data/checkpoints.db"  # sqlite file path, or a postgresql:// URL
    embedder: str = "hash"  # "fastembed" (real semantic model) or "hash" (offline, tests)


settings = Settings()
