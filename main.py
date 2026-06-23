import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher
from aiohttp import web
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

from config import BOT_TOKEN, RUN_MODE, WEBHOOK_HOST, WEBHOOK_PATH, PORT
import database as db

# Импорт роутеров из обработчиков
from handlers.common import router as common_router
from handlers.booking import router as booking_router
from handlers.my_bookings import router as my_bookings_router
from handlers.admin import router as admin_router
from handlers.master import router as master_router

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stdout
)
logger = logging.getLogger(__name__)

async def on_startup(bot: Bot):
    """Инициализация при старте."""
    logger.info("Инициализация базы данных PostgreSQL...")
    await db.init_db()
    logger.info("База данных успешно инициализирована!")

async def on_shutdown(bot: Bot):
    """Очистка ресурсов при остановке."""
    logger.info("Закрытие пула базы данных...")
    await db.close_db()
    logger.info("Ресурсы базы данных очищены.")

async def main():
    if not BOT_TOKEN or BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN_HERE":
        logger.error("КРИТИЧЕСКАЯ ОШИБКА: BOT_TOKEN не установлен в .env! Пожалуйста, укажите токен.")
        sys.exit(1)

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    # Регистрация функций жизненного цикла
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    # Регистрация роутеров
    dp.include_router(booking_router)
    dp.include_router(my_bookings_router)
    dp.include_router(admin_router)
    dp.include_router(master_router)
    dp.include_router(common_router)

    # Выбор режима работы
    if RUN_MODE == "webhook":
        if not WEBHOOK_HOST:
            logger.error("КРИТИЧЕСКАЯ ОШИБКА: Для режима webhook необходимо указать WEBHOOK_HOST в .env!")
            sys.exit(1)
            
        webhook_url = f"{WEBHOOK_HOST}{WEBHOOK_PATH}"
        logger.info(f"Настройка вебхука: {webhook_url}")
        
        # Устанавливаем вебхук
        await bot.set_webhook(
            url=webhook_url,
            drop_pending_updates=True
        )
        
        # Создаем веб-приложение aiohttp
        app = web.Application()
        
        # Настраиваем обработчик запросов вебхука
        webhook_requests_handler = SimpleRequestHandler(
            dispatcher=dp,
            bot=bot
        )
        webhook_requests_handler.register(app, path=WEBHOOK_PATH)
        
        # Связываем aiogram с aiohttp
        setup_application(app, dp, bot=bot)
        
        logger.info(f"Запуск веб-сервера на порту {PORT}...")
        
        # Запуск сервера
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, host="0.0.0.0", port=PORT)
        await site.start()
        
        # Бесконечный цикл для ожидания
        try:
            await asyncio.Event().wait()
        finally:
            await runner.cleanup()
            
    else:
        # Режим Polling (локальный запуск)
        logger.info("Запуск бота в режиме Polling...")
        # Сбрасываем вебхуки перед поллингом на всякий случай
        await bot.delete_webhook(drop_pending_updates=True)
        try:
            await dp.start_polling(bot)
        finally:
            await bot.session.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Бот остановлен.")
