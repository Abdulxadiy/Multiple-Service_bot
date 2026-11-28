"""Seyf API: PIN o'rnatish, sessiya tokeni, brute-force bloklash, IDOR."""
from tests.test_api_security import make_init_data


def H(uid, token=None):
    h = {"X-Telegram-Init-Data": make_init_data(user_id=uid)}
    if token:
        h["X-Vault-Token"] = token
    return h


def test_vault_flow(client):
    uid = 5001
    assert client.post("/api/vault/verify-pin", json={"pin": "1234"}, headers=H(uid)).status_code == 409

    # Zaif PIN rad etiladi
    assert client.post("/api/vault/set-pin", json={"pin": "1111"}, headers=H(uid)).status_code == 400

    r = client.post("/api/vault/set-pin", json={"pin": "73915"}, headers=H(uid))
    assert r.status_code == 200, r.text
    body = r.json()
    token, rec = body["vault_token"], body["recovery_code"]
    assert token and rec

    # Tokensiz akkauntlar ko'rinmaydi
    assert client.get("/api/vault/accounts", headers=H(uid)).status_code == 403

    cat = client.post("/api/vault/categories", json={"name": "Bank"}, headers=H(uid, token)).json()
    acc = client.post("/api/vault/accounts", json={
        "category_id": cat["id"], "title": "Click", "login": "me", "password": "p@ss"
    }, headers=H(uid, token))
    assert acc.status_code == 200, acc.text
    acc_id = acc.json()["id"]
    pw = client.get(f"/api/vault/accounts/{acc_id}/password", headers=H(uid, token))
    assert pw.json()["password"] == "p@ss"

    # Boshqa foydalanuvchi (o'z tokeni bilan ham) birovning akkauntini ko'ra olmaydi
    other = 5002
    t2 = client.post("/api/vault/set-pin", json={"pin": "48261"}, headers=H(other)).json()["vault_token"]
    assert client.get(f"/api/vault/accounts/{acc_id}/password", headers=H(other, t2)).status_code == 404
    # Birovning tokeni o'ziga ishlamaydi
    assert client.get("/api/vault/accounts", headers=H(other, token)).status_code == 403
    # Birovning kategoriyasiga akkaunt qo'sha olmaydi
    r = client.post("/api/vault/accounts", json={
        "category_id": cat["id"], "title": "x", "password": "y"
    }, headers=H(other, t2))
    assert r.status_code in (400, 403, 404)

    # Qulflash tokenni bekor qiladi
    assert client.post("/api/vault/lock", headers=H(uid, token)).status_code == 200
    assert client.get("/api/vault/accounts", headers=H(uid, token)).status_code == 403

    # Tiklash kodi bilan PIN tiklash va kod almashtirilishi
    r = client.post("/api/vault/recover-pin", json={"recovery_code": rec, "new_pin": "60482"}, headers=H(uid))
    assert r.status_code == 200, r.text
    assert r.json()["new_recovery_code"] != rec
    r = client.post("/api/vault/recover-pin", json={"recovery_code": rec, "new_pin": "60483"}, headers=H(uid))
    assert r.status_code != 200


def test_pin_bruteforce_lockout(client):
    uid = 5003
    client.post("/api/vault/set-pin", json={"pin": "83920"}, headers=H(uid))
    codes = [client.post("/api/vault/verify-pin", json={"pin": f"{1000 + i}"}, headers=H(uid)).status_code
             for i in range(8)]
    assert 429 in codes or 423 in codes, codes
    # Bloklangan paytda to'g'ri PIN ham qabul qilinmaydi
    assert client.post("/api/vault/verify-pin", json={"pin": "83920"}, headers=H(uid)).status_code != 200


def test_finance_balance_is_consistent(client):
    uid = 6001
    hd = H(uid)
    wallets = client.get("/api/finance/wallets", headers=hd).json()
    w = wallets[0]["id"]
    t = client.post("/api/finance/transactions", json={
        "type": "expense", "amount": 1000, "wallet_id": w, "category": "🍔 Oziq-ovqat"}, headers=hd)
    assert t.status_code == 200, t.text
    tid = t.json()["id"]
    client.put(f"/api/finance/transactions/{tid}", json={"amount": 2500}, headers=hd)
    bal = {x["id"]: x["balance"] for x in client.get("/api/finance/wallets", headers=hd).json()}
    assert bal[w] == -2500
    client.put(f"/api/finance/transactions/{tid}", json={"type": "income"}, headers=hd)
    bal = {x["id"]: x["balance"] for x in client.get("/api/finance/wallets", headers=hd).json()}
    assert bal[w] == 2500
    client.delete(f"/api/finance/transactions/{tid}", headers=hd)
    bal = {x["id"]: x["balance"] for x in client.get("/api/finance/wallets", headers=hd).json()}
    assert bal[w] == 0

    # Boshqa foydalanuvchining hamyoniga yozib bo'lmaydi
    r = client.post("/api/finance/transactions", json={
        "type": "expense", "amount": 5, "wallet_id": w, "category": "x"}, headers=H(6002))
    assert r.status_code in (400, 403, 404)


def test_reminder_timezone_offset(client):
    hd = H(7001)
    r = client.post("/api/reminders", json={"text": "<b>salom</b>", "remind_at": "2027-06-01T09:00:00+09:00"}, headers=hd)
    assert r.status_code == 200, r.text
    assert r.json()["remind_at"].startswith("2027-06-01T00:00:00")
    r = client.post("/api/reminders", json={"text": "x", "remind_at": "2000-01-01T09:00"}, headers=hd)
    assert r.status_code == 400
