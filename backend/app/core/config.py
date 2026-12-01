from pydantic_settings import BaseSettings, SettingsConfigDict


# Global application settings loaded from environment variables or .env file
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    API_V1_PREFIX: str = "/api/v1"
    PROJECT_NAME: str = "DirectChat"
    DATABASE_URL: str = "postgresql+psycopg://chat_user:chat_pass@postgres:5432/chat_db"


settings = Settings()
