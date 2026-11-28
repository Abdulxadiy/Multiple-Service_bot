"""Testlar uchun umumiy sozlamalar: vaqtinchalik SQLite baza, dev muhit, test kaliti."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_tmp = tempfile.mkdtemp(prefix="bot_tests_")
os.environ["ENVIRONMENT"] = "development"
os.environ["BOT_TOKEN"] = "123456:TEST_TOKEN"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp}/test.db"
os.environ["ENCRYPTION_KEY"] = "q2Vt1p2pX0yL3m4n5o6p7q8r9s0t1u2v3w4x5y6z7A8="  # faqat test uchun
os.environ.pop("REDIS_URL", None)

import asyncio  # noqa: E402
import pytest  # noqa: E402


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient
    from core.database.session import init_db
    from core.api.app import api_app

    asyncio.run(init_db())
    with TestClient(api_app) as c:
        yield c
