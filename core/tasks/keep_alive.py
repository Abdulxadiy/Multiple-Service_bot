import asyncio
import logging
import aiohttp
from config.settings import settings

logger = logging.getLogger(__name__)

async def keep_alive_worker(interval_seconds: int = 600) -> None:
    """
    Bulutli bepul serverlarda (Render, Koyeb) xizmat uxlab qolmasligi uchun
    har 10 daqiqada /api/health endpointiga so'rov yuborib turuvchi fondagi xizmat.
    """
    url = settings.MINI_APP_URL
    if not url:
        return

    health_url = f"{url.rstrip('/')}/api/health"
    logger.info(f"Keep-Alive xizmati tayyor: {health_url} har {interval_seconds}s da tekshiriladi.")

    # Server to'liq ishga tushib olishi uchun dastlabki 30 soniya kutish
    await asyncio.sleep(30)

    async with aiohttp.ClientSession() as session:
        while True:
            try:
                async with session.get(health_url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        logger.debug("Keep-alive ping muvaffaqiyatli: 200 OK")
                    else:
                        logger.warning(f"Keep-alive ping javobi: {resp.status}")
            except asyncio.CancelledError:
                logger.info("Keep-Alive xizmati to'xtatildi.")
                break
            except Exception as e:
                logger.debug(f"Keep-alive ping vaqtinchalik xatoligi: {e}")

            await asyncio.sleep(interval_seconds)
