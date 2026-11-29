"""Mini App uchun qo'shilgan API: kategoriya nomini o'zgartirish, davr bo'yicha hisobot,
eslatmani tahrirlash, tarixni tozalash, yangi tiklash kodi."""
from datetime import datetime, timedelta

from tests.test_api_security import make_init_data


def H(uid, token=None):
    h = {"X-Telegram-Init-Data": make_init_data(user_id=uid)}
    if token:
        h["X-Vault-Token"] = token
    return h


def test_finance_category_rename_and_period(client):
    uid = 7001
    cats = client.get("/api/finance/categories?type=expense", headers=H(uid)).json()
    cid = cats[0]["id"]
    r = client.put(f"/api/finance/categories/{cid}", json={"name": "Yangi nom"}, headers=H(uid))
    assert r.status_code == 200 and r.json()["name"] == "Yangi nom"
    # Birovning kategoriyasi
    assert client.put(f"/api/finance/categories/{cid}", json={"name": "x"}, headers=H(7002)).status_code == 404

    w = client.get("/api/finance/wallets", headers=H(uid)).json()[0]
    client.post("/api/finance/transactions", json={
        "wallet_id": w["id"], "type": "expense", "amount": 5000, "category": "Yangi nom"}, headers=H(uid))
    for period in ("today", "week", "month", "all"):
        ov = client.get(f"/api/finance/overview?period={period}", headers=H(uid))
        assert ov.status_code == 200
        assert ov.json()["month_expense"] == 5000
        assert ov.json()["category_breakdown"][0]["category"] == "Yangi nom"
    assert client.get("/api/finance/overview?period=bad", headers=H(uid)).status_code == 422


def test_reminder_edit_history_and_photo(client):
    uid = 7003
    when = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
    rem = client.post("/api/reminders", json={"text": "A", "remind_at": when}, headers=H(uid)).json()
    assert rem["has_photo"] is False

    later = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
    r = client.put(f"/api/reminders/{rem['id']}", json={"text": "B", "remind_at": later, "repeat_type": "daily"},
                   headers=H(uid))
    assert r.status_code == 200, r.text
    assert r.json()["text"] == "B" and r.json()["repeat_type"] == "daily"
    assert client.put(f"/api/reminders/{rem['id']}", json={"text": "x"}, headers=H(7004)).status_code == 404
    assert client.put(f"/api/reminders/{rem['id']}", json={"remind_at": "2000-01-01T10:00"},
                      headers=H(uid)).status_code == 400

    # Rasm yo'q eslatma
    assert client.get(f"/api/reminders/{rem['id']}/photo", headers=H(uid)).status_code == 404

    client.patch(f"/api/reminders/{rem['id']}/status", json={"status": "completed"}, headers=H(uid))
    hist = client.get("/api/reminders?status=completed", headers=H(uid)).json()
    assert [h["id"] for h in hist] == [rem["id"]] and hist[0]["completed_at"]
    r = client.delete("/api/reminders/history", headers=H(uid))
    assert r.status_code == 200 and r.json()["deleted"] == 1
    assert client.get("/api/reminders?status=completed", headers=H(uid)).json() == []


def test_new_recovery_code(client):
    uid = 7005
    assert client.post("/api/vault/new-recovery-code", json={"pin": "73915"}, headers=H(uid)).status_code == 409
    old = client.post("/api/vault/set-pin", json={"pin": "73915"}, headers=H(uid)).json()["recovery_code"]
    assert client.post("/api/vault/new-recovery-code", json={"pin": "00000"}, headers=H(uid)).status_code == 400
    r = client.post("/api/vault/new-recovery-code", json={"pin": "73915"}, headers=H(uid))
    assert r.status_code == 200
    new = r.json()["recovery_code"]
    assert new and new != old
    # Eski kod endi ishlamaydi, yangisi ishlaydi
    assert client.post("/api/vault/recover-pin", json={"recovery_code": old, "new_pin": "60482"},
                       headers=H(uid)).status_code != 200
    assert client.post("/api/vault/recover-pin", json={"recovery_code": new, "new_pin": "60482"},
                       headers=H(uid)).status_code == 200

    # PIN almashtirish (joriy PIN bilan)
    assert client.post("/api/vault/set-pin", json={"pin": "52814", "current_pin": "60482"},
                       headers=H(uid)).status_code == 200


def test_static_cache_and_gzip(client, tmp_path):
    """Statik fayllar uzoq keshlanadi va siqiladi, seyf javoblari siqilmaydi."""
    from fastapi.testclient import TestClient
    from core.api import app as app_module

    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>" + "x" * 2000 + "</html>")
    (dist / "assets" / "index-abc.js").write_text("console.log(1);" * 200)

    orig = app_module.Path
    try:
        # create_app dist papkasini __file__ ga nisbatan topadi; vaqtincha almashtiramiz
        real_resolve = orig.resolve

        def fake_resolve(self, *a, **k):
            r = real_resolve(self, *a, **k)
            if r.name == "dist" and r.parent.name == "webapp":
                return dist
            return r
        orig.resolve = fake_resolve
        app = app_module.create_app()
    finally:
        orig.resolve = real_resolve

    with TestClient(app) as c:
        r = c.get("/assets/index-abc.js", headers={"Accept-Encoding": "gzip"})
        assert r.status_code == 200
        assert "immutable" in r.headers["cache-control"]
        assert r.headers.get("content-encoding") == "gzip"
        r = c.get("/finance", headers={"Accept-Encoding": "gzip"})
        assert r.headers["cache-control"] == "no-cache"
        r = c.get("/api/vault/status", headers={"Accept-Encoding": "gzip", **H(7010)})
        assert r.headers.get("content-encoding") is None
