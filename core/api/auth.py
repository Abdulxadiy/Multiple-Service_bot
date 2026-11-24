import hmac
import hashlib
from urllib.parse import parse_qsl
from config.settings import settings

def get_secret_key(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()

def verify_hash(data_check_string: str, received_hash: str, bot_token: str) -> bool:
    secret_key = get_secret_key(bot_token)
    calculated_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(calculated_hash, received_hash)
