import asyncio
import logging
from aiogram import Bot, Dispatcher, F, types
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile

from data import MAPS_DATA

# Вставьте сюда ваш обновлённый токен от @BotFather:
BOT_TOKEN = "9245403896:AAHKEEWbx4iPYW04UdV_ZI118U2BMTOFhCs"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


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


def get_nade_back_keyboard(map_key: str) -> InlineKeyboardMarkup:
    map_name = MAPS_DATA.get(map_key, {}).get("name", "Карта")
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=f"⬅️ К списку раскидок ({map_name})",
            callback_data=f"map:{map_key}"
        )],
        [InlineKeyboardButton(
            text="🗺 В главное меню (Карты)",
            callback_data="back_to_maps"
        )]
    ])


async def safe_delete(message: types.Message):
    try:
        await message.delete()
    except TelegramBadRequest:
        pass


# --- Скрытый помощник для получения file_id ---
@dp.message(F.photo)
async def get_photo_file_id(message: types.Message):
    file_id = message.photo[-1].file_id
    await message.answer(
        f"✅ <b>Готово! Вот file_id этого скриншота:</b>\n\n"
        f"<code>\"{file_id}\"</code>\n\n"
        f"<i>Нажми на код выше, чтобы скопировать, и вставь в data.py в поле \"photo\".</i>",
        parse_mode="HTML"
    )


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer(
        "🎯 <b>База раскидок CS2</b>\n\n"
        "Выбери карту, чтобы посмотреть актуальные смоки, молики, флешки и инста-раскидки со спавна:",
        reply_markup=get_maps_keyboard(),
        parse_mode="HTML"
    )


@dp.callback_query(F.data == "back_to_maps")
async def back_to_maps(callback: types.CallbackQuery):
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
async def show_map_nades(callback: types.CallbackQuery):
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
async def show_nade_details(callback: types.CallbackQuery):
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

    await safe_delete(callback.message)
    await callback.message.answer_photo(
        photo=photo_source,
        caption=caption,
        reply_markup=get_nade_back_keyboard(map_key),
        parse_mode="HTML"
    )
    await callback.answer()


async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())