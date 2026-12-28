from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    groq_api_key: str = ""   # empty: no AI; only works with DEMO_FALLBACK=true
    llm_model: str = ""
    # Demo mode: if the AI is unavailable (no key, rate limit), read claims with simple rules instead of
    # failing, and label those claims clearly. For a public demo; leave off when measuring the AI.
    demo_fallback: bool = False
    # Optional second model for light tasks (injection check, follow-up questions, summaries).
    # Each Groq model has its own daily limit, so this spreads the load. Empty = use LLM_MODEL.
    llm_fast_model: str = ""
    llm_max_retries: int = 2
    llm_timeout_seconds: float = 30.0
    vision_model: str = "qwen/qwen3.8-27b"  # Groq vision model for the photo check (Step 17)
    check_photos_with_ai: bool = True
    check_text_with_ai: bool = True
    database_url: str = "sqlite:///./claimassist.db"

    # Sign-in (Step 9). Set a long random JWT_SECRET_KEY in .env for anything beyond local use.
    jwt_secret_key: str = "dev-only-secret-change-me-set-JWT_SECRET_KEY-in-env"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    bcrypt_rounds: int = 12
    demo_password: str = "claimassist-demo"  # synthetic demo accounts only

    # Policy check with RAG (Step 11)
    embedder: str = "hashing"  # "hashing" (no downloads) or "fastembed" (semantic, needs requirements-semantic.txt)
    fastembed_model: str = "BAAI/bge-small-en-v1.5"
    retrieval_top_k: int = 4
    policies_dir: Path = Path(__file__).resolve().parents[2] / "data" / "policies"
    auto_index_policies: bool = True  # index data/policies on startup if nothing is indexed yet

    # Comma-separated frontend origins allowed to call the API from another domain (deployment).
    cors_origins: str = ""

    # Photos (Step 13)
    upload_dir: Path = Path(__file__).resolve().parents[1] / "uploads"
    max_photo_bytes: int = 5 * 1024 * 1024
    max_photos_per_claim: int = 5

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()