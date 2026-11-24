import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config.settings import settings
from core.database.session import init_db, engine
from core.middlewares.throttling import ThrottlingMiddleware
from core.middlewares.user_middleware import UserTrackingMiddleware
from core.handlers.base import base_router
from services.password_manager.router import password_manager_router
from services.reminder_service.router import reminder_router
from services.finance_service.router import finance_router
from services.currency_service.router import currency_service_router
from core.tasks.cleaner import auto_delete_worker
from core.tasks.reminder_worker import reminder_worker
from core.tasks.keep_alive import keep_alive_worker

# Loglarni sozlash
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("main")

async def main():
    logger.info("Bot tizimi initsializatsiya qilinmoqda...")

    # 1. Shifrlash kalitini tekshirish
    encryption_key = settings.get_encryption_key()
    if not settings.ENCRYPTION_KEY:
        logger.warning(
            "⚠️  DIQQAT: ENCRYPTION_KEY .env faylida ko'rsatilmagan! "
            "Serverda (AWS/Docker) ishlaganda ushbu kalitni .env ga kiritish shart, "
            "aks holda konteyner o'chganda parollar yo'qoladi!"
        )

    # 2. Bazani ishga tushirish (jadvallarni yaratish)
    logger.info("Ma'lumotlar bazasi jadvallari tekshirilmoqda...")
    await init_db()
    logger.info("Baza muvaffaqiyatli tayyorlandi.")

    # Bot tokeni tekshiruvi
    if not settings.BOT_TOKEN or settings.BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        logger.warning(
            "\n" + "=" * 65 + "\n"
            "⚠️  DIQQAT! BOT_TOKEN SOZLANMAGAN!\n\n"
            "1. .env faylini oching.\n"
            "2. Telegram'da @BotFather ga o'tib botingizning tokenini oling.\n"
            "3. BOT_TOKEN=qatoriga tokenni yozing va faylni saqlang.\n"
            "4. Qaytadan 'python main.py' buyrug'ini ishga tushiring.\n"
            + "=" * 65
        )
        return

    # 3. Bot va Dispatcher obyektlari
    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    dp = Dispatcher()

    # 4. Middleware larni ro'yxatga olish (Anti-flood + User tracking)
    dp.message.middleware(ThrottlingMiddleware())
    dp.callback_query.middleware(ThrottlingMiddleware())
    dp.message.middleware(UserTrackingMiddleware())
    dp.callback_query.middleware(UserTrackingMiddleware())

    # 5. Modulli routerlarni ulash
    dp.include_router(base_router)
    dp.include_router(password_manager_router)
    dp.include_router(reminder_router)
    dp.include_router(finance_router)
    dp.include_router(currency_service_router)

    # 6. Fondagi xizmatlarni ishga tushirish
    cleaner_task = asyncio.create_task(auto_delete_worker(bot))
    reminder_task = asyncio.create_task(reminder_worker(bot))
    keep_alive_task = asyncio.create_task(keep_alive_worker())

    # 7. FastAPI REST API serverini ishga tushirish (Mini App uchun)
    import uvicorn
    from core.api import api_app

    server_config = uvicorn.Config(
        app=api_app,
        host=settings.API_HOST,
        port=settings.API_PORT,
        log_level="info",
        access_log=False
    )
    server = uvicorn.Server(server_config)
    api_task = asyncio.create_task(server.serve())
    logger.info(f"Mini App API serveri ishga tushdi: http://{settings.API_HOST}:{settings.API_PORT}")
    if settings.MINI_APP_URL:
        logger.info(f"📱 Telegram Mini App faol URL: {settings.MINI_APP_URL}")
    else:
        logger.info("ℹ️ MINI_APP_URL belgilanmagan (lokal rejim)")

    logger.info("Multiple-Service Bot tayyor va polling rejimida ishga tushmoqda...")

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        server.should_exit = True
        api_task.cancel()
        cleaner_task.cancel()
        reminder_task.cancel()
        keep_alive_task.cancel()
        await bot.session.close()
        await engine.dispose()
        logger.info("Bot to'xtatildi.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot to'xtatildi.")
