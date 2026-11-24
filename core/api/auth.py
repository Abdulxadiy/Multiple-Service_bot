import hmac
import hashlib
from config.settings import settings

def get_secret_key(bot_token: str) -> bytes:
    """Telegram WebAppData secret key generation"""
    return hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
