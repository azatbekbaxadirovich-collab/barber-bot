from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
import database as db
import keyboards as kb
import datetime

router = Router()

@router.message(F.text == "👤 Мои записи")
async def show_my_bookings(message: Message):
    bookings = await db.get_user_bookings(message.from_user.id)
    if not bookings:
        await message.answer("У вас нет активных записей.")
        return
        
    await message.answer("📋 **Ваши активные записи:**", parse_mode="Markdown")
    
    for b in bookings:
        # Форматируем дату для вывода
        try:
            dt = datetime.datetime.strptime(b['booking_date'], "%Y-%m-%d")
            formatted_date = dt.strftime("%d.%m.%Y")
        except ValueError:
            formatted_date = b['booking_date']
            
        text = (
            f"📝 **Запись #{b['id']}**\n"
            f"✂️ **Услуга:** {b['service_name']} ({b['service_price']} руб.)\n"
            f"💈 **Мастер:** {b['master_name']}\n"
            f"📅 **Дата:** {formatted_date}\n"
            f"🕒 **Время:** {b['booking_time']}\n"
            f"👤 **Имя клиента:** {b['client_name']}\n"
            f"📱 **Телефон:** {b['client_phone']}"
        )
        await message.answer(
            text, 
            reply_markup=kb.get_cancel_booking_keyboard(b['id']),
            parse_mode="Markdown"
        )

@router.callback_query(F.data.startswith("cancel_booking:"))
async def process_cancel_booking(callback: CallbackQuery):
    booking_id = int(callback.data.split(":")[1])
    
    # Получаем детали записи перед удалением для уведомления мастера
    booking = await db.get_booking_by_id(booking_id)
    
    success = await db.cancel_booking(booking_id, callback.from_user.id)
    if success:
        await callback.message.edit_text(
            f"❌ **Запись #{booking_id} была успешно отменена.**",
            parse_mode="Markdown"
        )
        
        # Уведомляем мастера, если он привязан
        if booking and booking['master_tg_id']:
            try:
                dt = datetime.datetime.strptime(booking['booking_date'], "%Y-%m-%d")
                formatted_date = dt.strftime("%d.%m.%Y")
            except ValueError:
                formatted_date = booking['booking_date']
                
            try:
                await callback.bot.send_message(
                    chat_id=booking['master_tg_id'],
                    text=(
                        f"⚠️ **Внимание: запись отменена клиентом!**\n\n"
                        f"👤 **Клиент:** {booking['client_name']} ({booking['client_phone']})\n"
                        f"✂️ **Услуга:** {booking['service_name']}\n"
                        f"📅 **Дата:** {formatted_date}\n"
                        f"🕒 **Время:** {booking['booking_time']}"
                    ),
                    parse_mode="Markdown"
                )
            except Exception as e:
                print(f"Failed to notify master {booking['master_tg_id']} about cancellation: {e}")
    else:
        await callback.answer("Не удалось отменить запись. Возможно, она уже отменена.", show_alert=True)
        
    await callback.answer()
