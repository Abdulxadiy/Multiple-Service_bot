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
from core.middlewares.private_only import PrivateChatOnlyMiddleware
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
async def setup_menu_button(bot: Bot) -> None:
    """Chat pastidagi menyu tugmasini Mini App'ga ulash (BotFather'da qo'lda sozlash shart emas)."""
    from aiogram.types import MenuButtonWebApp, MenuButtonCommands, WebAppInfo
    try:
        if settings.MINI_APP_URL.startswith("https://"):
            await bot.set_chat_menu_button(
                menu_button=MenuButtonWebApp(text="📱 Mini App", web_app=WebAppInfo(url=settings.MINI_APP_URL))
            )
            logger.info(f"📱 Telegram Mini App faol URL: {settings.MINI_APP_URL} (menyu tugmasi ulandi)")
        else:
            await bot.set_chat_menu_button(menu_button=MenuButtonCommands())
            if settings.MINI_APP_URL:
                logger.warning("MINI_APP_URL https:// bilan boshlanishi kerak — Telegram Mini App faqat HTTPS'da ishlaydi")
            else:
                logger.info("ℹ️ MINI_APP_URL belgilanmagan (Mini App tugmasi o'chiq)")
    except Exception as e:
        logger.warning(f"Menyu tugmasini sozlab bo'lmadi: {e}")


logger = logging.getLogger("main")

async def main():
    logger.info("Bot tizimi initsializatsiya qilinmoqda...")

    # 1. Shifrlash kalitini tekshirish (kalit topilmasa yoki noto'g'ri bo'lsa productionda ishga tushmaydi)
    try:
        settings.get_encryption_key()
    except RuntimeError as e:
        logger.critical(str(e))
        sys.exit(1)
    if not settings.ENCRYPTION_KEY:
        logger.warning(
            "⚠️  DIQQAT: ENCRYPTION_KEY .env da ko'rsatilmagan (kalit .secret_key faylidan olinmoqda). "
            "Uni .env ga ko'chirib qo'yish tavsiya etiladi, aks holda konteyner qayta yaratilganda parollar ochilmay qoladi!"
        )
    if not settings.is_production:
        logger.warning("⚠️  ENVIRONMENT=%s: development rejimi (Mini App autentifikatsiyasisiz test foydalanuvchi yoqilgan). "
                       "Serverda ENVIRONMENT=production bo'lishi shart!", settings.ENVIRONMENT)

    # 2. Bazani ishga tushirish (Alembic migratsiyalari)
    logger.info("Ma'lumotlar bazasi migratsiyalari tekshirilmoqda...")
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
    storage = None
    if settings.REDIS_URL:
        try:
            from aiogram.fsm.storage.redis import RedisStorage
            storage = RedisStorage.from_url(settings.REDIS_URL)
            logger.info("FSM holatlari Redis da saqlanadi.")
        except Exception as e:
            logger.error(f"Redis ga ulanib bo'lmadi, xotira (MemoryStorage) ishlatiladi: {e}")
            storage = None
    dp = Dispatcher(storage=storage) if storage else Dispatcher()

    # 4. Middleware lar: faqat shaxsiy chat -> Anti-flood -> User tracking
    dp.message.outer_middleware(PrivateChatOnlyMiddleware())
    dp.callback_query.outer_middleware(PrivateChatOnlyMiddleware())
    dp.message.middleware(ThrottlingMiddleware())
    dp.callback_query.middleware(ThrottlingMiddleware())
    user_tracking = UserTrackingMiddleware()
    dp.message.middleware(user_tracking)
    dp.callback_query.middleware(user_tracking)

    # 5. Modulli routerlarni ulash.
    # Tartib muhim: valyuta routeri ("100$") moliya routerining tezkor kiritishidan ("35000 tushlik") oldin turadi.
    dp.include_router(base_router)
    dp.include_router(password_manager_router)
    dp.include_router(reminder_router)
    dp.include_router(currency_service_router)
    dp.include_router(finance_router)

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
        access_log=False,
        proxy_headers=True,
        server_header=False,
    )
    server = uvicorn.Server(server_config)
    api_task = asyncio.create_task(server.serve())
    logger.info(f"Mini App API serveri ishga tushdi: http://{settings.API_HOST}:{settings.API_PORT}")
    await setup_menu_button(bot)

    logger.info("Multiple-Service Bot tayyor va polling rejimida ishga tushmoqda...")

    try:
        # drop_pending_updates=False: bot qayta ishga tushganda foydalanuvchi yuborgan xabarlar yo'qolmaydi
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        server.should_exit = True
        for task in (cleaner_task, reminder_task, keep_alive_task):
            task.cancel()
        try:
            await asyncio.wait_for(api_task, timeout=5)
        except Exception:
            api_task.cancel()
        await asyncio.gather(cleaner_task, reminder_task, keep_alive_task, return_exceptions=True)
        await bot.session.close()
        if storage is not None:
            await storage.close()
        await engine.dispose()
        logger.info("Bot to'xtatildi.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot to'xtatildi.")
