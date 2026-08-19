import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    BOT_TOKEN: str = "YOUR_BOT_TOKEN_HERE"
    WEBAPP_URL: str = "http://localhost:8000"
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000
    DATABASE_URL: str = f"sqlite+aiosqlite:///{BASE_DIR / 'taxi_bot.db'}"
    
    DEFAULT_CITY: str = "Москва"
    DEFAULT_LAT: float = 55.7558
    DEFAULT_LON: float = 37.6173
    
    DISPATCHER_PHONE: str = "+7 (800) 555-35-35"
    SUPPORT_USERNAME: str = "@taxi_support"
    
    # Pre-configured Tariffs
    TARIFFS: list[dict] = [
        {
            "code": "economy",
            "name": "Эконом",
            "icon": "🚗",
            "description": "Быстро и выгодно на каждый день",
            "base_price": 120,
            "per_km_price": 25,
            "per_minute_price": 5,
            "min_price": 150,
            "multiplier": 1.0,
        },
        {
            "code": "comfort",
            "name": "Комфорт",
            "icon": "🚘",
            "description": "Просторный салон и кондиционер",
            "base_price": 180,
            "per_km_price": 35,
            "per_minute_price": 7,
            "min_price": 220,
            "multiplier": 1.35,
        },
        {
            "code": "business",
            "name": "Бизнес",
            "icon": "💼",
            "description": "Премиальные седаны и безупречный сервис",
            "base_price": 350,
            "per_km_price": 55,
            "per_minute_price": 12,
            "min_price": 450,
            "multiplier": 2.0,
        },
        {
            "code": "minivan",
            "name": "Минивэн",
            "icon": "🚐",
            "description": "Для больших компаний до 6 мест",
            "base_price": 300,
            "per_km_price": 45,
            "per_minute_price": 10,
            "min_price": 380,
            "multiplier": 1.7,
        },
        {
            "code": "delivery",
            "name": "Доставка",
            "icon": "📦",
            "description": "Курьерская доставка посылок и документов",
            "base_price": 140,
            "per_km_price": 28,
            "per_minute_price": 5,
            "min_price": 180,
            "multiplier": 1.1,
        }
    ]

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
