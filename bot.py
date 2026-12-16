import asyncio
import json
import logging
import os
import pprint
from aiogram import Bot, Dispatcher, F, types
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile, BufferedInputFile

from data import MAPS_DATA, PLACEHOLDER_IMG

# 1. Токен берётся из настроек Bothost
BOT_TOKEN = os.getenv("BOT_TOKEN")

# 2. ВПИШИТЕ СЮДА ВАШ ЧИСЛОВОЙ TELEGRAM ID (узнать можно в @userinfobot):
ADMIN_ID = 1615438473

PHOTOS_DB_FILE = "custom_photos.json"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


class EditPhotoState(StatesGroup):
    waiting_for_photo = State()


def load_custom_photos():
    if os.path.exists(PHOTOS_DB_FILE):
        try:
            with open(PHOTOS_DB_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            for map_key, nades in saved.items():
                if map_key in MAPS_DATA:
                    for nade_key, photo_id in nades.items():
                        if nade_key in MAPS_DATA[map_key]["nades"]:
                            MAPS_DATA[map_key]["nades"][nade_key]["photo"] = photo_id
        except Exception as e:
            logging.error(f"Ошибка загрузки фото: {e}")


def save_custom_photo(map_key: str, nade_key: str, photo_id: str):
    MAPS_DATA[map_key]["nades"][nade_key]["photo"] = photo_id
    saved = {}
    if os.path.exists(PHOTOS_DB_FILE):
        try:
            with open(PHOTOS_DB_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
        except Exception:
            saved = {}
    saved.setdefault(map_key, {})[nade_key] = photo_id
    with open(PHOTOS_DB_FILE, "w", encoding="utf-8") as f:
        json.dump(saved, f, ensure_ascii=False, indent=2)


def get_maps_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    row = []
    for map_key, map_info in MAPS_DATA.items():
        row.append(InlineKeyboardButton(
            text=f"🗺 {map_info['name']}",
            callback_data=f"map:{map_key}"
        ))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_nades_keyboard(map_key: str) -> InlineKeyboardMarkup:
    nades = MAPS_DATA.get(map_key, {}).get("nades", {})
    buttons = []
    for nade_key, nade_info in nades.items():
        buttons.append([InlineKeyboardButton(
            text=nade_info["title"],
            callback_data=f"nade:{map_key}:{nade_key}"
        )])
    buttons.append([InlineKeyboardButton(
        text="⬅️ Назад к выбору карты",
        callback_data="back_to_maps"
    )])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_nade_back_keyboard(map_key: str, nade_key: str, is_admin: bool = False) -> InlineKeyboardMarkup:
    map_name = MAPS_DATA.get(map_key, {}).get("name", "Карта")
    keyboard = []
    if is_admin:
        keyboard.append([InlineKeyboardButton(
            text="🖼 Заменить фото (Админ)",
            callback_data=f"edit_photo:{map_key}:{nade_key}"
        )])
    keyboard.extend([
        [InlineKeyboardButton(
            text=f"⬅️ К списку раскидок ({map_name})",
            callback_data=f"map:{map_key}"
        )],
        [InlineKeyboardButton(
            text="🗺 В главное меню (Карты)",
            callback_data="back_to_maps"
        )]
    ])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


async def safe_delete(message: types.Message):
    try:
        await message.delete()
    except TelegramBadRequest:
        pass


@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🎯 <b>База раскидок CS2</b>\n\n"
        "Выбери карту, чтобы посмотреть актуальные смоки, молики, флешки и инста-раскидки со спавна:",
        reply_markup=get_maps_keyboard(),
        parse_mode="HTML"
    )


@dp.callback_query(F.data == "back_to_maps")
async def back_to_maps(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    text = (
        "🎯 <b>База раскидок CS2</b>\n\n"
        "Выбери карту из списка ниже:"
    )
    if callback.message.photo:
        await safe_delete(callback.message)
        await callback.message.answer(text, reply_markup=get_maps_keyboard(), parse_mode="HTML")
    else:
        await callback.message.edit_text(text, reply_markup=get_maps_keyboard(), parse_mode="HTML")
    await callback.answer()


@dp.callback_query(F.data.startswith("map:"))
async def show_map_nades(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    map_key = callback.data.split(":")[1]
    map_info = MAPS_DATA.get(map_key)

    if not map_info:
        await callback.answer("Карта не найдена!", show_alert=True)
        return

    text = f"🗺 Карта: <b>{map_info['name']}</b>\nВыбери интересующую гранату:"

    if callback.message.photo:
        await safe_delete(callback.message)
        await callback.message.answer(text, reply_markup=get_nades_keyboard(map_key), parse_mode="HTML")
    else:
        await callback.message.edit_text(text, reply_markup=get_nades_keyboard(map_key), parse_mode="HTML")
    await callback.answer()


@dp.callback_query(F.data.startswith("nade:"))
async def show_nade_details(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    parts = callback.data.split(":")
    if len(parts) < 3:
        await callback.answer("Некорректные данные!", show_alert=True)
        return

    _, map_key, nade_key = parts
    map_info = MAPS_DATA.get(map_key)
    if not map_info:
        await callback.answer("Карта не найдена!", show_alert=True)
        return

    nade_info = map_info.get("nades", {}).get(nade_key)
    if not nade_info:
        await callback.answer("Раскидка не найдена!", show_alert=True)
        return

    caption = (
        f"🗺 <b>{map_info['name']}</b> | {nade_info['title']}\n\n"
        f"📌 <b>Как бросать:</b>\n{nade_info['desc']}"
    )
    if len(caption) > 1024:
        caption = caption[:1020] + "..."

    photo_source = nade_info["photo"]
    if "/" in photo_source or "\\" in photo_source:
        if not photo_source.startswith(("http://", "https://")):
            photo_source = FSInputFile(photo_source)

    is_admin = (callback.from_user.id == ADMIN_ID)
    await safe_delete(callback.message)
    try:
        await callback.message.answer_photo(
            photo=photo_source,
            caption=caption,
            reply_markup=get_nade_back_keyboard(map_key, nade_key, is_admin=is_admin),
            parse_mode="HTML"
        )
    except TelegramBadRequest:
        await callback.message.answer_photo(
            photo=PLACEHOLDER_IMG,
            caption=caption + "\n\n⚠️ <i>(Ошибка загрузки старого фото, замените его через кнопку ниже)</i>",
            reply_markup=get_nade_back_keyboard(map_key, nade_key, is_admin=is_admin),
            parse_mode="HTML"
        )
    await callback.answer()


@dp.callback_query(F.data.startswith("edit_photo:"))
async def start_edit_photo(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("Нет прав!", show_alert=True)
        return

    _, map_key, nade_key = callback.data.split(":")
    nade_title = MAPS_DATA[map_key]["nades"][nade_key]["title"]

    await state.set_state(EditPhotoState.waiting_for_photo)
    await state.update_data(map_key=map_key, nade_key=nade_key)

    cancel_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data=f"nade:{map_key}:{nade_key}")]
    ])
    await callback.message.answer(
        f"📤 Отправь мне новый скриншот для раскидки:\n<b>{nade_title}</b>",
        reply_markup=cancel_kb,
        parse_mode="HTML"
    )
    await callback.answer()


@dp.message(EditPhotoState.waiting_for_photo, F.photo)
async def receive_new_photo(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return

    data = await state.get_data()
    map_key = data["map_key"]
    nade_key = data["nade_key"]
    file_id = message.photo[-1].file_id

    save_custom_photo(map_key, nade_key, file_id)
    await state.clear()

    back_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👀 Посмотреть обновлённую карточку", callback_data=f"nade:{map_key}:{nade_key}")],
        [InlineKeyboardButton(text="⬅️ К списку гранат карты", callback_data=f"map:{map_key}")]
    ])
    await message.answer(
        "✅ <b>Фото успешно обновлено!</b>\n"
        "Оно уже доступно всем пользователям. Когда закончишь добавлять скриншоты, отправь команду /export, чтобы скачать готовый файл data.py.",
        reply_markup=back_kb,
        parse_mode="HTML"
    )


@dp.message(Command("export"))
async def export_data_py(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return

    formatted_dict = pprint.pformat(MAPS_DATA, indent=4, width=120, sort_dicts=False)
    file_content = (
        f'PLACEHOLDER_IMG = "{PLACEHOLDER_IMG}"\n\n'
        f'MAPS_DATA = {formatted_dict}\n'
    )
    doc = BufferedInputFile(file_content.encode("utf-8"), filename="data.py")
    await message.answer_document(
        document=doc,
        caption="📦 <b>Вот твой обновлённый файл data.py!</b>\nЗамени им старый файл на GitHub, чтобы сохранить все загруженные фото навсегда.",
        parse_mode="HTML"
    )


async def main():
    load_custom_photos()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
