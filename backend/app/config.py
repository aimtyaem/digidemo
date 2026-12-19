from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./digital_democracy.db"
    jwt_secret: str = "development-only-change-me"
    jwt_expire_minutes: int = 60
    cors_origins: str = "http://localhost:5173,https://aimtyaem.github.io"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
