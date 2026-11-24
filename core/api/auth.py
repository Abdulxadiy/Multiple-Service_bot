import hmac
import hashlib
import json
import time
from urllib.parse import parse_qsl
from config.settings import settings

def parse_user_payload(user_raw: str) -> dict:
    if not user_raw:
        raise ValueError("user ma'lumoti yo'q")
    return json.loads(user_raw)
