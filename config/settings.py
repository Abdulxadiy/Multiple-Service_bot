import os
import logging
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from cryptography.fernet import Fernet

logger = logging.getLogger("config")
BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    BOT_TOKEN: str = ""
    DATABASE_URL: str = f"sqlite+aiosqlite:///{BASE_DIR}/bot.db"
    ENCRYPTION_KEY: str = ""
    AUTO_DELETE_MINUTES: int = 20
    ENVIRONMENT: str = "production"

    # Database Pool sozlamalari (PostgreSQL uchun)
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_RECYCLE: int = 300  # AWS RDS idle uzilishlarini oldini olish uchun (soniyalarda)

    # Xavfsizlik va Anti-spam sozlamalari
    RATE_LIMIT_DELAY: float = 0.5  # Xabarlar oralig'i (soniya)
    MAX_PIN_ATTEMPTS: int = 5       # Ketma-ket xato urinishlar limiti
    PIN_LOCKOUT_MINUTES: int = 10   # Bloklanish vaqti (daqiqa)

    # Mini App va API sozlamalari
    MINI_APP_URL: str = ""
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8080
    API_CORS_ORIGINS: str = "*"

    model_config = SettingsConfigDict(
        env_file=f"{BASE_DIR}/.env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @field_validator("API_PORT", mode="before")
    @classmethod
    def assemble_api_port(cls, v: int | str | None) -> int:
        # Bulutli platformalar (Render, Koyeb, Railway, Heroku) PORT muhit o'zgaruvchisini beradi
        port_env = os.getenv("PORT")
        if port_env:
            try:
                return int(port_env)
            except ValueError:
                pass
        if v:
            try:
                return int(v)
            except ValueError:
                pass
        return 8080

    @field_validator("MINI_APP_URL", mode="before")
    @classmethod
    def assemble_mini_app_url(cls, v: str | None) -> str:
        if v and v.strip():
            return v.strip().rstrip("/")
        # Render.com avtomatik beradigan HTTPS URL (masalan: https://my-bot.onrender.com)
        render_url = os.getenv("RENDER_EXTERNAL_URL")
        if render_url and render_url.strip():
            return render_url.strip().rstrip("/")
        # Koyeb.com avtomatik beradigan public domen
        koyeb_domain = os.getenv("KOYEB_PUBLIC_DOMAIN")
        if koyeb_domain and koyeb_domain.strip():
            return f"https://{koyeb_domain.strip().rstrip('/')}"
        # Railway.app avtomatik beradigan static URL
        railway_url = os.getenv("RAILWAY_STATIC_URL")
        if railway_url and railway_url.strip():
            return f"https://{railway_url.strip().rstrip('/')}"
        return ""

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def assemble_db_connection(cls, v: str | None) -> str:
        if not v:
            return f"sqlite+aiosqlite:///{BASE_DIR}/bot.db"
        # Agar postgres:// yoki postgresql:// ko'rinishida berilsa, uni asyncpg ga o'giramiz
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql+asyncpg://", 1)
        if v.startswith("postgresql://") and not v.startswith("postgresql+asyncpg://"):
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        if v.startswith("sqlite://") and not v.startswith("sqlite+aiosqlite://"):
            return v.replace("sqlite://", "sqlite+aiosqlite://", 1)
        return v

    def get_encryption_key(self) -> bytes:
        if self.ENCRYPTION_KEY:
            return self.ENCRYPTION_KEY.strip().encode()

        # Agar .env da kalit bo'lmasa, .secret_key faylidan tekshiramiz
        key_file = BASE_DIR / ".secret_key"
        if key_file.exists():
            key = key_file.read_bytes().strip()
            if key:
                return key

        # Agar umuman kalit bo'lmasa, yangi yaratiladi (faqat birinchi lokal ishga tushish uchun)
        new_key = Fernet.generate_key()
        key_file.write_bytes(new_key)
        logger.warning(
            "⚠️ Yangi ENCRYPTION_KEY generatsiya qilindi va .secret_key fayliga saqlandi. "
            "Productionda ushbu kalitni .env fayliga ENCRYPTION_KEY qilib ko'chirish shart!"
        )
        return new_key

settings = Settings()
