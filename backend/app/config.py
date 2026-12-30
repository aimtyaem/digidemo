import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import model_validator

class Settings(BaseSettings):
    environment: str = "development"
    database_url: str = "sqlite:///./digital_democracy.db"
    jwt_secret: str = "development-only-change-me"
    jwt_expire_minutes: int = 30
    cors_origins: str = "http://localhost:5173,https://aimtyaem.github.io"
    trusted_hosts: str = "*"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def validate_production_settings(self):
        if self.environment.lower() in {"production", "prod"}:
            if self.jwt_secret == "development-only-change-me" or len(self.jwt_secret) < 32:
                raise ValueError("Production requires a unique JWT_SECRET of at least 32 characters")
            if "*" in [x.strip() for x in self.cors_origins.split(",")]:
                raise ValueError("Wildcard CORS origins are forbidden in production")
            if self.database_url.startswith("sqlite"):
                raise ValueError("Production requires a server database; SQLite is development/test only")
        return self

settings = Settings()
