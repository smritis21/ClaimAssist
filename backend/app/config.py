from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    groq_api_key: str
    llm_model: str
    llm_max_retries: int = 2
    llm_timeout_seconds: float = 30.0
    database_url: str = "sqlite:///./claimassist.db"

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()