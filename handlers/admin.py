from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from config import ADMIN_IDS
import database as db
import datetime

router = Router()

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

def get_admin_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton(text="📅 На сегодня", callback_data="admin_view:today"),
            InlineKeyboardButton(text="📅 На завтра", callback_data="admin_view:tomorrow")
        ],
        [
            InlineKeyboardButton(text="📋 Все активные записи", callback_data="admin_view:all")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)

@router.message(Command("admin"))
async def cmd_admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("У вас нет прав администратора. Ваш Telegram ID: `" + str(message.from_user.id) + "`", parse_mode="Markdown")
        return
        
    await message.answer(
        "💼 **Панель администратора**\n\nВыберите интересующий период для просмотра записей:",
        reply_markup=get_admin_keyboard(),
        parse_mode="Markdown"
    )

@router.callback_query(F.data.startswith("admin_view:"))
async def process_admin_view(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("У вас нет прав администратора.", show_alert=True)
        return
        
    period = callback.data.split(":")[1]
    now = datetime.datetime.now()
    
    if period == "today":
        date_str = now.strftime("%Y-%m-%d")
        title = f"Записи на сегодня ({now.strftime('%d.%m.%Y')}):"
    elif period == "tomorrow":
        tomorrow = now + datetime.timedelta(days=1)
        date_str = tomorrow.strftime("%Y-%m-%d")
        title = f"Записи на завтра ({tomorrow.strftime('%d.%m.%Y')}):"
    else:
        date_str = None
        title = "Все активные записи в системе:"
        
    bookings = await db.get_bookings_for_admin(date_str)
    
    if not bookings:
        await callback.message.edit_text(
            f"💼 **{title}**\n\nЗаписей не обнаружено.",
            reply_markup=get_admin_keyboard(),
            parse_mode="Markdown"
        )
        await callback.answer()
        return
        
    text = f"💼 **{title}**\n\n"
    for b in bookings:
        try:
            dt = datetime.datetime.strptime(b['booking_date'], "%Y-%m-%d")
            formatted_date = dt.strftime("%d.%m.%Y")
        except ValueError:
            formatted_date = b['booking_date']
            
        text += (
            f"📍 **Запись #{b['id']}**\n"
            f"  🕒 Время: `{b['booking_time']}` ({formatted_date})\n"
            f"  ✂️ Услуга: {b['service_name']} ({b['service_price']} руб.)\n"
            f"  💈 Мастер: {b['master_name']}\n"
            f"  👤 Клиент: {b['client_name']} ({b['client_phone']})\n"
            f"---------------------------\n"
        )
        
    # Разбиваем сообщение, если оно слишком длинное
    if len(text) > 4000:
        # Для простоты обрезаем или шлем частями. В MVP отправим частями
        parts = [text[i:i+4000] for i in range(0, len(text), 4000)]
        for part in parts[:-1]:
            await callback.message.answer(part, parse_mode="Markdown")
        await callback.message.answer(parts[-1], reply_markup=get_admin_keyboard(), parse_mode="Markdown")
    else:
        await callback.message.edit_text(text, reply_markup=get_admin_keyboard(), parse_mode="Markdown")
        
    await callback.answer()
