from aiogram import Bot, Dispatcher, types
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ContentType
from aiogram.utils import executor
import logging
from datetime import datetime

API_TOKEN = "YOUR_BOT_TOKEN"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot)
app = Flask(__name__)

# --- Конфиг тем/групп ---
TOPIC_CONFIG = {
    "🗣 Разговоры о важном": -1001234567890,  # сюда пересылаем разговоры
    "🎟 Талоны": -1001234567891,             # сюда пересылаем талоны
    "📊 Оценки": -1001234567892,             # сюда пересылаем оценки
    "🏠 Домашка": -1001234567893             # сюда пересылаем домашку/материалы
}

# --- Главное меню ---
main_kb = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
for cmd in TOPIC_CONFIG.keys():
    main_kb.add(KeyboardButton(cmd))

# --- Кнопки для Талоны ---
talon_kb = ReplyKeyboardMarkup(resize_keyboard=True)
talon_kb.add(KeyboardButton("❌ Отсутствует"))
talon_kb.add(KeyboardButton("🍽 Питается"))
talon_kb.add(KeyboardButton("👨‍👩‍👧‍👦 Многодетный(ая)"))

# --- Кнопки для оценок ---
grade_kb = ReplyKeyboardMarkup(resize_keyboard=True)
for g in ["2","3","4","5"]:
    grade_kb.add(KeyboardButton(g))

# --- Кто заполняет ---
role_kb = ReplyKeyboardMarkup(resize_keyboard=True)
role_kb.add(KeyboardButton("Староста"), KeyboardButton("Классный руководитель"))

# --- Предмет только ИЗО ---
subject_izo = "ИЗО"

# --- Хранение состояния пользователя ---
user_state = {}  # user_id -> dict {topic, step, fio, role, attach_photo}

# --- Старт ---
@dp.message_handler(commands=['start'])
async def start(message: types.Message):
    welcome = (
        "👋 Привет! Я твой школьный помощник 🤖\n\n"
        "Выбери раздел:\n"
        "🗣 Разговоры о важном\n"
        "🎟 Талоны\n"
        "📊 Оценки\n"
        "🏠 Домашка / Материалы урока"
    )
    await message.answer(welcome, reply_markup=main_kb)

# --- Выбор темы ---
@dp.message_handler(lambda m: m.text in TOPIC_CONFIG.keys())
async def choose_topic(message: types.Message):
    user_state[message.from_user.id] = {"topic": message.text, "step": None, "fio": None, "role": None}
    topic = message.text
    if topic in ["🎟 Талоны","📊 Оценки"]:
        await message.answer("Выберите кто заполняет:", reply_markup=role_kb)
        user_state[message.from_user.id]["step"] = "select_role"
    elif topic == "🏠 Домашка":
        await message.answer("Отправляйте файл или фото, они будут пересланы в тему Домашка.", reply_markup=main_kb)
    else:
        await message.answer("Отправляйте текст, фото или файлы для темы 'Разговоры о важном'.", reply_markup=main_kb)

# --- Основная обработка сообщений ---
@dp.message_handler(content_types=ContentType.ANY)
async def handle_all(message: types.Message):
    uid = message.from_user.id
    state = user_state.get(uid)
    if not state:
        await message.answer("⚠ Сначала выберите раздел.", reply_markup=main_kb)
        return

    topic = state["topic"]
    target_chat_id = TOPIC_CONFIG[topic]

    # --- Разговоры о важном ---
    if topic == "🗣 Разговоры о важном":
        text = f"{datetime.now().strftime('%d.%m.%Y %H:%M')} | {message.from_user.full_name}:\n{message.text or ''}"
        if message.document:
            await bot.send_document(chat_id=target_chat_id, document=message.document.file_id, caption=text)
        elif message.photo:
            await bot.send_photo(chat_id=target_chat_id, photo=message.photo[-1].file_id, caption=text)
        elif message.text:
            await bot.send_message(chat_id=target_chat_id, text=text)
        await message.answer("✅ Отправлено.", reply_markup=main_kb)
        return

    # --- Талоны и оценки: выбор роли ---
    if state["step"] == "select_role" and message.text in ["Староста","Классный руководитель"]:
        state["role"] = message.text
        if topic == "🎟 Талоны":
            await message.answer("Выберите статус:", reply_markup=talon_kb)
            state["step"] = "select_talon"
        elif topic == "📊 Оценки":
            await message.answer(f"Предмет: {subject_izo}. Введите ФИО ученика:", reply_markup=main_kb)
            state["step"] = "enter_fio"
        return

    # --- Талоны ---
    if topic == "🎟 Талоны" and state["step"] == "select_talon" and message.text in ["❌ Отсутствует","🍽 Питается","👨‍👩‍👧‍👦 Многодетный(ая)"]:
        text = f"{datetime.now().strftime('%d.%m.%Y %H:%M')} | {message.text} | Заполнил: {state['role']} ({message.from_user.full_name})"
        await bot.send_message(chat_id=target_chat_id, text=text)
        await message.answer("✅ Отправлено.", reply_markup=main_kb)
        state["step"] = None
        return

    # --- Оценки ---
    if topic == "📊 Оценки":
        if state["step"] == "enter_fio" and message.text:
            state["fio"] = message.text
            await message.answer(f"ФИО: {message.text}. Теперь выберите оценку:", reply_markup=grade_kb)
            state["step"] = "select_grade"
        elif state["step"] == "select_grade" and message.text in ["2","3","4","5"]:
            caption = f"{datetime.now().strftime('%d.%m.%Y %H:%M')} | ИЗО — {state['fio']} → {message.text} | Выставил: {state['role']} ({message.from_user.full_name})"
            if message.photo:
                await bot.send_photo(chat_id=target_chat_id, photo=message.photo[-1].file_id, caption=caption)
            else:
                await bot.send_message(chat_id=target_chat_id, text=caption)
            await message.answer("✅ Оценка отправлена!", reply_markup=main_kb)
            state["step"] = None
        return

    # --- Домашка / Материалы урока ---
    if topic == "🏠 Домашка":
        caption = f"{datetime.now().strftime('%d.%m.%Y %H:%M')} | {message.from_user.full_name}"
        if message.document:
            await bot.send_document(chat_id=target_chat_id, document=message.document.file_id, caption=caption)
        elif message.photo:
            await bot.send_photo(chat_id=target_chat_id, photo=message.photo[-1].file_id, caption=caption)
        elif message.text:
            await bot.send_message(chat_id=target_chat_id, text=caption + "\n" + message.text)
        await message.answer("✅ Отправлено.", reply_markup=main_kb)
        return

from aiogram import executor
executor.start_polling(dp, skip_updates=True)shd
