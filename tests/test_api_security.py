import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest

from core.api.auth import validate_telegram_init_data

TOKEN = "123456:TEST_TOKEN"


def make_init_data(user_id=42, auth_date=None, token=TOKEN, tamper=False):
    data = {
        "auth_date": str(int(auth_date if auth_date is not None else time.time())),
        "query_id": "AAE",
        "user": json.dumps({"id": user_id, "first_name": "Ali", "username": "ali"}),
    }
    dcs = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    data["hash"] = hmac.new(secret, dcs.encode(), hashlib.sha256).hexdigest()
    if tamper:
        data["user"] = json.dumps({"id": 1, "first_name": "Hacker"})
    return urlencode(data)


# ---------- initData ----------

def test_init_data_valid():
    assert validate_telegram_init_data(make_init_data(), TOKEN)["id"] == 42


def test_init_data_tampered():
    with pytest.raises(ValueError):
        validate_telegram_init_data(make_init_data(tamper=True), TOKEN)


def test_init_data_wrong_token():
    with pytest.raises(ValueError):
        validate_telegram_init_data(make_init_data(token="999:OTHER"), TOKEN)


def test_init_data_expired():
    with pytest.raises(ValueError):
        validate_telegram_init_data(make_init_data(auth_date=time.time() - 3 * 86400), TOKEN)


def test_init_data_future():
    with pytest.raises(ValueError):
        validate_telegram_init_data(make_init_data(auth_date=time.time() + 3600), TOKEN)


def test_init_data_too_long():
    with pytest.raises(ValueError):
        validate_telegram_init_data("a" * 5000, TOKEN)


def test_api_rejects_forged_init_data(client):
    r = client.get("/api/dashboard", headers={"X-Telegram-Init-Data": make_init_data(tamper=True)})
    assert r.status_code == 401


def test_api_accepts_real_init_data(client):
    r = client.get("/api/dashboard", headers={"X-Telegram-Init-Data": make_init_data(user_id=777)})
    assert r.status_code == 200
    assert r.json()["user"]["telegram_id"] == 777


# ---------- Static fayllar / path traversal ----------

@pytest.mark.parametrize("path", [
    "/%2e%2e/config/settings.py",
    "/..%2fconfig/settings.py",
    "/%2e%2e/%2e%2e/etc/passwd",
    "/assets/%2e%2e/%2e%2e/main.py",
])
def test_no_path_traversal(client, path):
    r = client.get(path)
    assert "BOT_TOKEN" not in r.text
    assert "root:x:" not in r.text
    assert "import" not in r.text[:200]


def test_unknown_api_is_404(client):
    assert client.get("/api/does-not-exist").status_code == 404


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert "no-store" in r.headers.get("cache-control", "")
