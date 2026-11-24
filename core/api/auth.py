import hmac
import hashlib
import time
from urllib.parse import parse_qsl
from config.settings import settings

def validate_auth_date(auth_date: int, max_age_seconds: int = 86400 * 3) -> bool:
    if settings.ENVIRONMENT == "production":
        return (time.time() - auth_date) <= max_age_seconds
    return True
