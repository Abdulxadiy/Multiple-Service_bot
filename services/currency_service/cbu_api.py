import time
import logging
import aiohttp

logger = logging.getLogger("cbu_service")

CBU_API_URL = "https://cbu.uz/uz/arkhiv-kursov-valyut/json/"
CACHE_TTL = 3600  # 1 soat (soniyalarda)

FAILURE_RETRY_SECONDS = 300  # CBU ishlamasa, 5 daqiqa davomida qayta urinmaymiz (sahifalar 10 soniya kutib qolmasligi uchun)

_cached_rates = {}
_last_fetch_time = 0
_last_failure_time = 0
_fetch_lock = None


def _get_lock():
    global _fetch_lock
    if _fetch_lock is None:
        import asyncio
        _fetch_lock = asyncio.Lock()
    return _fetch_lock

POPULAR_CURRENCIES = ["USD", "EUR", "RUB", "KZT", "TRY", "GBP", "AED", "CNY"]

CURRENCY_FLAGS = {
    "USD": "🇺🇸",
    "EUR": "🇪🇺",
    "RUB": "🇷🇺",
    "KZT": "🇰🇿",
    "TRY": "🇹🇷",
    "GBP": "🇬🇧",
    "AED": "🇦🇪",
    "CNY": "🇨🇳",
    "UZS": "🇺🇿"
}

async def fetch_cbu_rates(force_refresh: bool = False) -> dict:
    """O'zbekiston Markaziy Bankining rasmiy kurslarini asinxron olish (kesh bilan)"""
    global _cached_rates, _last_fetch_time, _last_failure_time

    now = time.time()
    if not force_refresh and _cached_rates and (now - _last_fetch_time < CACHE_TTL):
        return _cached_rates
    if not force_refresh and (now - _last_failure_time < FAILURE_RETRY_SECONDS):
        return _cached_rates or _fallback_rates()

    async with _get_lock():
        # Boshqa so'rov kutish vaqtida yangilab qo'ygan bo'lishi mumkin
        now = time.time()
        if not force_refresh and _cached_rates and (now - _last_fetch_time < CACHE_TTL):
            return _cached_rates

        headers = {"User-Agent": "MultipleServiceBot/1.0"}
        try:
            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.get(CBU_API_URL, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status == 200:
                        data = await response.json(content_type=None)
                        rates_map = {}
                        for item in data:
                            ccy = item.get("Ccy")
                            if not ccy:
                                continue
                            try:
                                rates_map[ccy] = {
                                    "code": str(item.get("Code") or ""),
                                    "ccy": ccy,
                                    "name_uz": item.get("CcyNm_UZ") or ccy,
                                    "rate": float(item.get("Rate", 0)),
                                    "diff": float(item.get("Diff", 0) or 0),
                                    "date": item.get("Date") or "",
                                    "nominal": int(item.get("Nominal", 1) or 1),
                                }
                            except (TypeError, ValueError):
                                continue
                        if rates_map:
                            _cached_rates = rates_map
                            _last_fetch_time = now
                            logger.info("Markaziy Bank valyuta kurslari muvaffaqiyatli yangilandi.")
                            return _cached_rates
                    logger.error(f"CBU API xatosi, status: {response.status}")
        except Exception as e:
            logger.error(f"CBU API dan kurslarni yuklashda xatolik: {e}")

        _last_failure_time = time.time()

    # Agar xatolik bo'lsa va eski kesh bo'lsa qaytaramiz
    if _cached_rates:
        return _cached_rates
    return _fallback_rates()


def _fallback_rates() -> dict:
    """Favqulodda zaxira: CBU bilan umuman aloqa bo'lmaganda. Qiymatlar TAXMINIY va eskirgan
    bo'lishi mumkin — `is_fallback` belgisi orqali foydalanuvchiga ogohlantirish ko'rsatiladi."""
    base = {
        "USD": ("840", "AQSH dollari", 12055.0),
        "EUR": ("978", "Yevro", 13570.0),
        "RUB": ("643", "Rossiya rubli", 144.0),
    }
    return {
        ccy: {"code": code, "ccy": ccy, "name_uz": name, "rate": rate, "diff": 0.0,
              "date": "taxminiy (CBU ishlamayapti)", "nominal": 1, "is_fallback": True}
        for ccy, (code, name, rate) in base.items()
    }


def rates_are_fallback(rates: dict) -> bool:
    return any(v.get("is_fallback") for v in rates.values())

def convert(amount: float, from_ccy: str, to_ccy: str, rates: dict) -> float:
    """Valyutani boshqasiga konvertatsiya qilish"""
    from_ccy = from_ccy.upper()
    to_ccy = to_ccy.upper()

    if from_ccy == to_ccy:
        return amount

    # Barcha hisob-kitob so'm (UZS) orqali
    if from_ccy == "UZS":
        to_rate = rates[to_ccy]["rate"] / rates[to_ccy].get("nominal", 1)
        return amount / to_rate

    from_rate = rates[from_ccy]["rate"] / rates[from_ccy].get("nominal", 1)
    amount_in_uzs = amount * from_rate

    if to_ccy == "UZS":
        return amount_in_uzs

    to_rate = rates[to_ccy]["rate"] / rates[to_ccy].get("nominal", 1)
    return amount_in_uzs / to_rate
