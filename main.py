import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message
from telethon import TelegramClient
from telethon.tl.functions.account import UpdateStatusRequest

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

API_ID = 25054610
API_HASH = '372623a6a4484c587a9d56e8a1644710'
BOT_TOKEN = '8425258063:AAGtmLJmlswW-meyZhVVvzUfOKZB10lezO0'
ADMIN_ID = 7465469653
PHONE_NUMBER = '+79006492979'

is_online = True

client = TelegramClient('userbot_session', API_ID, API_HASH)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

async def keep_online():
    global is_online
    while True:
        if is_online:
            try:
                await client(UpdateStatusRequest(offline=False))
                logger.info("Отправлен запрос на поддержание онлайн-статуса")
            except Exception as e:
                logger.error(f"Ошибка при отправке запроса: {e}")
        await asyncio.sleep(10)

@dp.message(Command("on"))
async def cmd_on(message: Message):
    global is_online
    if message.from_user.id == ADMIN_ID:
        is_online = True
        logger.info(f"✅ Режим вечного онлайн ВКЛЮЧЕН (команда от {message.from_user.id})")
        await message.answer("✅ Вечный онлайн включен.")
    else:
        logger.warning(f"⚠️ Попытка использовать /on от неавторизованного пользователя {message.from_user.id}")

@dp.message(Command("off"))
async def cmd_off(message: Message):
    global is_online
    if message.from_user.id == ADMIN_ID:
        is_online = False
        logger.info(f"❌ Режим вечного онлайн ВЫКЛЮЧЕН (команда от {message.from_user.id})")
        await message.answer("❌ Вечный онлайн выключен.")
    else:
        logger.warning(f"⚠️ Попытка использовать /off от неавторизованного пользователя {message.from_user.id}")

async def main():
    await client.start(phone=PHONE_NUMBER)
    logger.info("Userbot запущен")
    asyncio.create_task(keep_online())
    logger.info("Бот включен и готов к работе")
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())