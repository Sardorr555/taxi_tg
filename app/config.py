from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    BOT_TOKEN: str = "YOUR_BOT_TOKEN_HERE"
    
    # PostgreSQL + asyncpg connection string
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/taxi"
    
    # API Server configuration
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000
    
    # Default City & Location
    DEFAULT_CITY: str = "Ташкент"
    DEFAULT_LAT: float = 41.2995
    DEFAULT_LON: float = 69.2401
    
    # Driver Dispatch configuration
    DRIVER_SEARCH_RADIUS_KM: float = 5.0
    DRIVER_LOCATION_TIMEOUT: int = 60  # seconds
    
    # General
    DEFAULT_LANGUAGE: str = "ru"
    DEBUG: bool = False

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def driver_search_radius_meters(self) -> float:
        return self.DRIVER_SEARCH_RADIUS_KM * 1000.0


settings = Settings()
