"""PIN-kod va seyf sessiyalari xavfsizligi (bot va Mini App uchun umumiy).

* Xato urinishlar bazada (`pin_lockouts`) saqlanadi — restart yoki bot/Mini App
  orasida almashib urinish orqali limitni chetlab o'tib bo'lmaydi.
* Mini App seyf tokenlari bazada faqat SHA-256 xeshi ko'rinishida saqlanadi.
"""
import hashlib
import logging
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import settings
from core.database.models import PinLockout, User, VaultSession
from utils.crypto import hash_secret, is_legacy_hash, verify_secret

logger = logging.getLogger("security")


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class PinCheckResult:
    ok: bool
    locked: bool = False          # hozir bloklangan (urinish qabul qilinmadi yoki endi bloklandi)
    remaining_seconds: int = 0    # blok tugashiga qolgan vaqt
    attempts_left: int = 0        # bloklanishgacha qolgan urinishlar

    @property
    def wait_minutes(self) -> int:
        return max(1, (self.remaining_seconds + 59) // 60)


async def _get_lockout(session: AsyncSession, user_id: int) -> PinLockout | None:
    return await session.get(PinLockout, user_id)


async def get_lock_status(session: AsyncSession, user_id: int) -> tuple[bool, int]:
    """(bloklanganmi, qolgan_soniyalar)"""
    row = await _get_lockout(session, user_id)
    if row and row.locked_until and row.locked_until > _now():
        return True, int((row.locked_until - _now()).total_seconds())
    return False, 0


async def register_failure(session: AsyncSession, user_id: int) -> PinCheckResult:
    row = await _get_lockout(session, user_id)
    now = _now()
    if row is None:
        row = PinLockout(user_id=user_id, failed_attempts=0)
        session.add(row)
    elif row.locked_until and row.locked_until <= now:
        # Oldingi blok muddati tugagan — hisobni qaytadan boshlaymiz
        row.failed_attempts = 0
        row.locked_until = None

    row.failed_attempts = (row.failed_attempts or 0) + 1
    if row.failed_attempts >= settings.MAX_PIN_ATTEMPTS:
        row.locked_until = now + timedelta(minutes=settings.PIN_LOCKOUT_MINUTES)
        row.failed_attempts = 0
        await session.commit()
        logger.warning("Foydalanuvchi %s PIN/tiklash kodini ko'p marta xato kiritdi va bloklandi.", user_id)
        return PinCheckResult(ok=False, locked=True, remaining_seconds=settings.PIN_LOCKOUT_MINUTES * 60)

    await session.commit()
    return PinCheckResult(ok=False, attempts_left=settings.MAX_PIN_ATTEMPTS - row.failed_attempts)


async def reset_failures(session: AsyncSession, user_id: int) -> None:
    await session.execute(delete(PinLockout).where(PinLockout.user_id == user_id))
    await session.commit()


async def check_secret_with_lockout(
    session: AsyncSession, user_id: int, plain: str, hashed: str | None
) -> PinCheckResult:
    """Har qanday maxfiy qiymatni (PIN, tiklash kodi) brute-force himoyasi bilan tekshirish."""
    locked, remaining = await get_lock_status(session, user_id)
    if locked:
        return PinCheckResult(ok=False, locked=True, remaining_seconds=remaining)

    if hashed and verify_secret(plain, hashed):
        await reset_failures(session, user_id)
        return PinCheckResult(ok=True)

    return await register_failure(session, user_id)


async def verify_user_pin(session: AsyncSession, user: User, plain_pin: str) -> PinCheckResult:
    """Foydalanuvchi PIN-kodini tekshirish (+ eski xeshni PBKDF2 ga yangilash)."""
    result = await check_secret_with_lockout(session, user.telegram_id, plain_pin, user.pin_hash)
    if result.ok:
        await upgrade_pin_hash_if_needed(session, user, plain_pin)
    return result


async def upgrade_pin_hash_if_needed(session: AsyncSession, user: User, plain_pin: str) -> None:
    """Eski SHA-256 PIN xeshini zamonaviy PBKDF2 formatiga avtomatik yangilash."""
    if user.pin_hash and is_legacy_hash(user.pin_hash):
        try:
            user.pin_hash = hash_secret(plain_pin)
            await session.commit()
            logger.info("Foydalanuvchi %s PIN xeshi PBKDF2 formatiga yangilandi.", user.telegram_id)
        except Exception as e:
            logger.error("PIN xeshini yangilashda xatolik: %s", e)


def validate_new_pin(pin: str) -> str | None:
    """Yangi PIN talablari. Xato bo'lsa xabar matnini qaytaradi."""
    if len(pin) < 4:
        return "PIN-kod kamida 4 ta belgidan iborat bo'lishi kerak."
    if len(pin) > 20:
        return "PIN-kod 20 ta belgidan oshmasligi kerak."
    if pin.isdigit() and len(set(pin)) == 1:
        return "PIN-kod bir xil raqamlardan iborat bo'lmasligi kerak (masalan 1111)."
    if pin in ("1234", "12345", "123456", "0000", "4321", "1212"):
        return "Bu PIN-kod juda oddiy. Boshqasini tanlang."
    return None


# ---------------- Mini App seyf sessiyalari ----------------

def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def create_vault_session(session: AsyncSession, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = _now()
    # Muddati o'tgan sessiyalarni tozalab ketamiz (jadval o'sib ketmasligi uchun)
    await session.execute(delete(VaultSession).where(VaultSession.expires_at < now))
    session.add(VaultSession(
        token_hash=_hash_token(token),
        user_id=user_id,
        expires_at=now + timedelta(minutes=settings.VAULT_SESSION_MINUTES),
    ))
    await session.commit()
    return token


async def verify_vault_session(session: AsyncSession, user_id: int, token: str | None) -> bool:
    if not token or len(token) > 200:
        return False
    row = await session.get(VaultSession, _hash_token(token))
    if not row or row.user_id != user_id:
        return False
    if row.expires_at < _now():
        await session.delete(row)
        await session.commit()
        return False
    return True


async def revoke_vault_session(session: AsyncSession, token: str | None) -> None:
    if token:
        await session.execute(delete(VaultSession).where(VaultSession.token_hash == _hash_token(token)))
        await session.commit()


async def revoke_all_vault_sessions(session: AsyncSession, user_id: int) -> None:
    """PIN o'zgarganda yoki tiklanganda barcha ochiq sessiyalarni yopish."""
    await session.execute(delete(VaultSession).where(VaultSession.user_id == user_id))
    await session.commit()


# ---------------- Bot ichidagi "seyf ochiq" holati ----------------
# PIN to'g'ri kiritilgandan so'ng qisqa muddat davomida tahrirlash/o'chirish amallariga ruxsat.
# Xotirada saqlanadi: restartda seyf qulflanadi (bu xavfsiz yo'nalish).
_bot_unlocked: dict[int, float] = {}


def bot_unlock(user_id: int) -> None:
    _bot_unlocked[user_id] = time.monotonic() + settings.VAULT_SESSION_MINUTES * 60
    if len(_bot_unlocked) > 5000:
        now = time.monotonic()
        for uid in [u for u, exp in _bot_unlocked.items() if exp < now]:
            _bot_unlocked.pop(uid, None)


def bot_is_unlocked(user_id: int) -> bool:
    exp = _bot_unlocked.get(user_id)
    if exp is None:
        return False
    if exp < time.monotonic():
        _bot_unlocked.pop(user_id, None)
        return False
    return True


def bot_lock(user_id: int) -> None:
    _bot_unlocked.pop(user_id, None)
