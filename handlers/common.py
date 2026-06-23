from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message
import database as db
import keyboards as kb

router = Router()

@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "💈 Добро пожаловать в наш барбершоп!\n\n"
        "Здесь вы можете записаться к мастеру, выбрать удобную дату и время, а также управлять своими записями.\n\n"
        "Используйте меню ниже для навигации.",
        reply_markup=kb.get_main_menu()
    )

@router.message(F.text == "📍 Контакты")
async def show_contacts(message: Message):
    await message.answer(
        "📍 **Наш адрес:** ул. Красивых Стрижек, д. 10\n"
        "📞 **Телефон:** +7 (999) 123-45-67\n"
        "🕒 **Режим работы:** Ежедневно с 10:00 до 20:00\n\n"
        "Ждем вас!",
        parse_mode="Markdown"
    )

@router.message(F.text == "✂️ Услуги и цены")
async def show_services(message: Message):
    services = await db.get_services()
    text = "✂️ **Наши услуги и цены:**\n\n"
    for s in services:
        text += f"• **{s['name']}**\n  💵 Цена: {s['price']} руб.\n  🕒 Длительность: {s['duration']} мин.\n\n"
    await message.answer(text, parse_mode="Markdown")

@router.message(F.text == "💈 Наши мастера")
async def show_masters(message: Message):
    masters = await db.get_masters()
    text = "💈 **Наши мастера:**\n\n"
    for m in masters:
        desc = m['description'] if m['description'] else "Профессиональный барбер."
        text += f"• **{m['name']}**\n  📝 {desc}\n\n"
    await message.answer(text, parse_mode="Markdown")
