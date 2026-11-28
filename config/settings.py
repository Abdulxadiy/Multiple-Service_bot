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

    # Ovozni matnga o'girish (ixtiyoriy). Bo'sh bo'lsa Google STT ishlatiladi.
    GROQ_API_KEY: str = ""

    # FSM holatlarini saqlash (ixtiyoriy). Masalan: redis://localhost:6379/0
    # Bo'sh bo'lsa xotirada saqlanadi (restartda foydalanuvchi jarayonlari bekor bo'ladi).
    REDIS_URL: str = ""

    # Database Pool sozlamalari (PostgreSQL uchun)
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_RECYCLE: int = 300  # AWS RDS idle uzilishlarini oldini olish uchun (soniyalarda)

    # Xavfsizlik va Anti-spam sozlamalari
    RATE_LIMIT_DELAY: float = 0.5  # Xabarlar oralig'i (soniya)
    MAX_PIN_ATTEMPTS: int = 5       # Ketma-ket xato urinishlar limiti
    PIN_LOCKOUT_MINUTES: int = 10   # Bloklanish vaqti (daqiqa)
    VAULT_SESSION_MINUTES: int = 15  # PIN kiritilgandan keyin seyf ochiq turadigan vaqt
    INIT_DATA_MAX_AGE: int = 86400   # Mini App initData amal qilish muddati (soniya)
    MAX_VOICE_SECONDS: int = 180     # Qabul qilinadigan ovozli xabarning maksimal davomiyligi

    # Mini App va API sozlamalari
    MINI_APP_URL: str = ""
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8080
    API_CORS_ORIGINS: str = ""  # vergul bilan: https://a.com,https://b.com (bo'sh = faqat o'z domeni)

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

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() not in ("development", "dev", "local", "test")

    def get_encryption_key(self) -> bytes:
        """Fernet shifrlash kalitini qaytaradi.

        Tartib: 1) ENCRYPTION_KEY muhit o'zgaruvchisi, 2) .secret_key fayli,
        3) faqat development rejimida yangi kalit yaratiladi.
        Productionda kalit topilmasa bot ishga tushmaydi — aks holda yangi kalit
        yaratilib, eski parollar abadiy ochilmay qolardi.
        """
        global _cached_key
        if _cached_key is not None:
            return _cached_key

        key: bytes | None = None
        if self.ENCRYPTION_KEY and self.ENCRYPTION_KEY.strip():
            key = self.ENCRYPTION_KEY.strip().encode()
        else:
            key_file = BASE_DIR / ".secret_key"
            if key_file.exists():
                file_key = key_file.read_bytes().strip()
                if file_key:
                    key = file_key
                    if self.is_production:
                        logger.warning(
                            "⚠️ ENCRYPTION_KEY .secret_key faylidan o'qildi. Uni ENCRYPTION_KEY muhit "
                            "o'zgaruvchisiga ko'chirib, faylni serverdan xavfsiz joyga olib qo'ying."
                        )

        if key is None:
            if self.is_production:
                raise RuntimeError(
                    "ENCRYPTION_KEY topilmadi! Productionda yangi kalit avtomatik yaratilmaydi "
                    "(aks holda saqlangan parollar ochilmay qoladi). .env ga ENCRYPTION_KEY qo'shing. "
                    "Yangi kalit: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
                )
            key = Fernet.generate_key()
            (BASE_DIR / ".secret_key").write_bytes(key)
            logger.warning("⚠️ Development: yangi ENCRYPTION_KEY yaratildi va .secret_key fayliga saqlandi.")

        try:
            Fernet(key)
        except Exception as e:
            raise RuntimeError(
                "ENCRYPTION_KEY noto'g'ri formatda. U 32 baytli url-safe base64 (44 belgili) "
                "Fernet kaliti bo'lishi kerak."
            ) from e

        _cached_key = key
        return key


_cached_key: bytes | None = None

settings = Settings()
