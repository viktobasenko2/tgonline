import asyncio
import logging
import json
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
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

CONFIG_FILE = 'user_config.json'

is_online = True
client = None
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

class AuthStates(StatesGroup):
    waiting_phone = State()
    waiting_code = State()
    waiting_2fa = State()

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)
    return None

def save_config(phone):
    with open(CONFIG_FILE, 'w') as f:
        json.dump({'phone': phone}, f)

def create_number_keyboard(current_value="", input_type="code"):
    buttons = []
    
    # Цифры 1-9
    for i in range(0, 9, 3):
        row = []
        for j in range(3):
            num = i + j + 1
            row.append(InlineKeyboardButton(text=str(num), callback_data=f"num_{input_type}_{num}"))
        buttons.append(row)
    
    # Нижний ряд: стереть, 0, отправить
    buttons.append([
        InlineKeyboardButton(text="⬅️ Стереть", callback_data=f"del_{input_type}"),
        InlineKeyboardButton(text="0", callback_data=f"num_{input_type}_0"),
        InlineKeyboardButton(text="✅ Отправить", callback_data=f"submit_{input_type}")
    ])
    
    return InlineKeyboardMarkup(inline_keyboard=buttons)

async def keep_online():
    global is_online
    while True:
        if is_online and client and client.is_connected():
            try:
                await client(UpdateStatusRequest(offline=False))
                logger.info("Отправлен запрос на поддержание онлайн-статуса")
            except Exception as e:
                logger.error(f"Ошибка при отправке запроса: {e}")
        await asyncio.sleep(10)

@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        await message.answer("⛔ Доступ запрещен")
        return
    
    config = load_config()
    if config:
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Включить онлайн", callback_data="on")],
            [InlineKeyboardButton(text="❌ Выключить онлайн", callback_data="off")],
            [InlineKeyboardButton(text="🔄 Переавторизация", callback_data="reauth")]
        ])
        await message.answer(f"📱 Авторизован: {config['phone']}\n\nВыберите действие:", reply_markup=keyboard)
    else:
        await message.answer("👋 Добро пожаловать! Для начала работы нужно авторизоваться.\n\n📱 Отправьте номер телефона в формате: +79001234567")
        await state.set_state(AuthStates.waiting_phone)

@dp.message(AuthStates.waiting_phone)
async def process_phone(message: Message, state: FSMContext):
    global client
    if message.from_user.id != ADMIN_ID:
        return
    
    phone = message.text.strip()
    msg = await message.answer("⏳ Подключаюсь...")
    
    try:
        if client:
            await client.disconnect()
        client = TelegramClient('userbot_session', API_ID, API_HASH)
        await client.connect()
        
        if not client.is_connected():
            raise Exception("Не удалось подключиться к Telegram")
        
        await client.send_code_request(phone)
        await state.update_data(phone=phone, code="")
        await state.set_state(AuthStates.waiting_code)
        
        keyboard = create_number_keyboard("", "code")
        await msg.edit_text("📨 Код отправлен в Telegram!\n\n🔢 Введите код:\n\n", reply_markup=keyboard)
    except Exception as e:
        logger.error(f"Ошибка при отправке кода: {e}")
        await msg.edit_text(f"❌ Ошибка: {e}\n\nОтправьте номер телефона еще раз.")
        await state.clear()

@dp.callback_query(F.data.startswith("num_code_"))
async def process_code_digit(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    digit = callback.data.split("_")[-1]
    data = await state.get_data()
    current_code = data.get("code", "")
    new_code = current_code + digit
    
    await state.update_data(code=new_code)
    keyboard = create_number_keyboard(new_code, "code")
    await callback.message.edit_text(f"📨 Код отправлен в Telegram!\n\n🔢 Введите код:\n{new_code}", reply_markup=keyboard)
    await callback.answer()

@dp.callback_query(F.data == "del_code")
async def delete_code_digit(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    data = await state.get_data()
    current_code = data.get("code", "")
    new_code = current_code[:-1] if current_code else ""
    
    await state.update_data(code=new_code)
    keyboard = create_number_keyboard(new_code, "code")
    await callback.message.edit_text(f"📨 Код отправлен в Telegram!\n\n🔢 Введите код:\n{new_code}", reply_markup=keyboard)
    await callback.answer()

@dp.callback_query(F.data == "submit_code")
async def submit_code(callback: CallbackQuery, state: FSMContext):
    global client
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    data = await state.get_data()
    code = data.get("code", "")
    phone = data.get("phone", "")
    
    if not code:
        await callback.answer("❌ Введите код!", show_alert=True)
        return
    
    await callback.message.edit_text(f"⏳ Проверяю код: {code}...")
    
    try:
        await client.sign_in(phone, code)
        save_config(phone)
        await state.clear()
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Включить онлайн", callback_data="on")],
            [InlineKeyboardButton(text="❌ Выключить онлайн", callback_data="off")]
        ])
        await callback.message.edit_text("✅ Авторизация успешна!\n\nВыберите действие:", reply_markup=keyboard)
        logger.info("Userbot успешно авторизован")
        asyncio.create_task(keep_online())
    except Exception as e:
        error_str = str(e)
        if "Two-steps verification" in error_str or "2FA" in error_str or "password" in error_str.lower():
            await state.update_data(password="")
            await state.set_state(AuthStates.waiting_2fa)
            keyboard = create_number_keyboard("", "2fa")
            await callback.message.edit_text("🔐 Требуется пароль 2FA\n\n🔢 Введите пароль:\n", reply_markup=keyboard)
        else:
            logger.error(f"Ошибка при вводе кода: {e}")
            await state.update_data(code="")
            keyboard = create_number_keyboard("", "code")
            await callback.message.edit_text(f"❌ Неверный код: {e}\n\n� Введите код еще раз:\n", reply_markup=keyboard)

@dp.callback_query(F.data.startswith("num_2fa_"))
async def process_2fa_digit(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    digit = callback.data.split("_")[-1]
    data = await state.get_data()
    current_password = data.get("password", "")
    new_password = current_password + digit
    
    await state.update_data(password=new_password)
    keyboard = create_number_keyboard(new_password, "2fa")
    masked = "*" * len(new_password)
    await callback.message.edit_text(f"🔐 Требуется пароль 2FA\n\n🔢 Введите пароль:\n{masked}", reply_markup=keyboard)
    await callback.answer()

@dp.callback_query(F.data == "del_2fa")
async def delete_2fa_digit(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    data = await state.get_data()
    current_password = data.get("password", "")
    new_password = current_password[:-1] if current_password else ""
    
    await state.update_data(password=new_password)
    keyboard = create_number_keyboard(new_password, "2fa")
    masked = "*" * len(new_password)
    await callback.message.edit_text(f"🔐 Требуется пароль 2FA\n\n🔢 Введите пароль:\n{masked}", reply_markup=keyboard)
    await callback.answer()

@dp.callback_query(F.data == "submit_2fa")
async def submit_2fa(callback: CallbackQuery, state: FSMContext):
    global client
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    data = await state.get_data()
    password = data.get("password", "")
    phone = data.get("phone", "")
    
    if not password:
        await callback.answer("❌ Введите пароль!", show_alert=True)
        return
    
    await callback.message.edit_text("⏳ Проверяю пароль...")
    
    try:
        await client.sign_in(password=password)
        save_config(phone)
        await state.clear()
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Включить онлайн", callback_data="on")],
            [InlineKeyboardButton(text="❌ Выключить онлайн", callback_data="off")]
        ])
        await callback.message.edit_text("✅ Авторизация успешна!\n\nВыберите действие:", reply_markup=keyboard)
        logger.info("Userbot успешно авторизован с 2FA")
        asyncio.create_task(keep_online())
    except Exception as e:
        logger.error(f"Ошибка при вводе 2FA: {e}")
        await state.update_data(password="")
        keyboard = create_number_keyboard("", "2fa")
        await callback.message.edit_text(f"❌ Неверный пароль: {e}\n\n🔢 Введите пароль еще раз:\n", reply_markup=keyboard)

@dp.callback_query(F.data == "on")
async def callback_on(callback: CallbackQuery):
    global is_online
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    is_online = True
    logger.info(f"✅ Режим вечного онлайн ВКЛЮЧЕН (команда от {callback.from_user.id})")
    await callback.answer("✅ Онлайн включен")
    await callback.message.edit_text("✅ Вечный онлайн включен", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Выключить онлайн", callback_data="off")]
    ]))

@dp.callback_query(F.data == "off")
async def callback_off(callback: CallbackQuery):
    global is_online
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    is_online = False
    logger.info(f"❌ Режим вечного онлайн ВЫКЛЮЧЕН (команда от {callback.from_user.id})")
    await callback.answer("❌ Онлайн выключен")
    await callback.message.edit_text("❌ Вечный онлайн выключен", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Включить онлайн", callback_data="on")]
    ]))

@dp.callback_query(F.data == "reauth")
async def callback_reauth(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("⛔ Доступ запрещен", show_alert=True)
        return
    
    if os.path.exists(CONFIG_FILE):
        os.remove(CONFIG_FILE)
    if os.path.exists('userbot_session.session'):
        os.remove('userbot_session.session')
    
    await callback.message.edit_text("🔄 Переавторизация\n\n📱 Отправьте номер телефона в формате: +79001234567")
    await state.set_state(AuthStates.waiting_phone)
    await callback.answer("🔄 Начата переавторизация")

async def main():
    global client
    config = load_config()
    
    if config and os.path.exists('userbot_session.session'):
        try:
            client = TelegramClient('userbot_session', API_ID, API_HASH)
            await client.connect()
            if await client.is_user_authorized():
                logger.info("Userbot подключен из сохраненной сессии")
                asyncio.create_task(keep_online())
            else:
                logger.warning("Сессия недействительна, требуется переавторизация")
        except Exception as e:
            logger.error(f"Ошибка при подключении сессии: {e}")
    
    logger.info("Бот включен и готов к работе")
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())
