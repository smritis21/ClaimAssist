from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    groq_api_key: str
    llm_model: str
    llm_max_retries: int = 2
    llm_timeout_seconds: float = 30.0
    database_url: str = "sqlite:///./claimassist.db"

    # Sign-in (Step 9). Set a long random JWT_SECRET_KEY in .env for anything beyond local use.
    jwt_secret_key: str = "dev-only-secret-change-me-set-JWT_SECRET_KEY-in-env"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    bcrypt_rounds: int = 12
    demo_password: str = "claimassist-demo"  # synthetic demo accounts only

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()