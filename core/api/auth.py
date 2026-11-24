import hmac
import hashlib
from urllib.parse import parse_qsl
from config.settings import settings

def get_secret_key(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()

def build_data_check_string(init_data: str) -> tuple[str, str | None, dict]:
    parsed = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = parsed.pop("hash", None)
    data_str = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
    return data_str, received_hash, parsed
