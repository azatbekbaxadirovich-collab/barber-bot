from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
import database as db
import keyboards as kb
from states import BookingStates
import datetime

router = Router()

@router.message(F.text == "📅 Записаться")
async def start_booking(message: Message, state: FSMContext):
    await state.clear()
    services = await db.get_services()
    if not services:
        await message.answer("Извините, сейчас нет доступных услуг.")
        return
        
    await state.set_state(BookingStates.choosing_service)
    await message.answer(
        "Выберите интересующую вас услугу из списка ниже:",
        reply_markup=kb.get_services_keyboard(services)
    )

@router.message(F.text == "❌ Отменить запись", BookingStates())
async def cancel_booking_process(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Процесс записи отменен.",
        reply_markup=kb.get_main_menu()
    )

@router.callback_query(F.data.startswith("select_service:"), BookingStates.choosing_service)
async def process_service(callback: CallbackQuery, state: FSMContext):
    service_id = int(callback.data.split(":")[1])
    service = await db.get_service_by_id(service_id)
    
    await state.update_data(service_id=service_id, service_name=service['name'], service_price=service['price'])
    
    masters = await db.get_masters()
    await state.set_state(BookingStates.choosing_master)
    
    await callback.message.edit_text(
        f"Вы выбрали услугу: **{service['name']}**\n\nТеперь выберите мастера:",
        reply_markup=kb.get_masters_keyboard(masters),
        parse_mode="Markdown"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("select_master:"), BookingStates.choosing_master)
async def process_master(callback: CallbackQuery, state: FSMContext):
    master_id = int(callback.data.split(":")[1])
    
    if master_id == 0:
        master_name = "Любой свободный мастер"
    else:
        master = await db.get_master_by_id(master_id)
        master_name = master['name']
        
    await state.update_data(master_id=master_id, master_name=master_name)
    await state.set_state(BookingStates.choosing_date)
    
    await callback.message.edit_text(
        f"Выбран мастер: **{master_name}**\n\nВыберите желаемую дату:",
        reply_markup=kb.get_dates_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("select_date:"), BookingStates.choosing_date)
async def process_date(callback: CallbackQuery, state: FSMContext):
    date_str = callback.data.split(":")[1]
    
    # Форматируем дату для вывода
    try:
        dt = datetime.datetime.strptime(date_str, "%Y-%m-%d")
        formatted_date = dt.strftime("%d.%m.%Y")
    except ValueError:
        formatted_date = date_str
        
    data = await state.get_data()
    master_id = data['master_id']
    
    slots = await db.get_available_slots(master_id, date_str)
    
    if not slots:
        await callback.message.answer(
            f"К сожалению, на дату {formatted_date} свободных слотов к выбранному мастеру нет.\n"
            "Пожалуйста, выберите другую дату:"
        )
        await callback.answer()
        return
        
    await state.update_data(booking_date=date_str, formatted_date=formatted_date)
    await state.set_state(BookingStates.choosing_time)
    
    await callback.message.edit_text(
        f"Дата записи: **{formatted_date}**\n\nВыберите свободное время:",
        reply_markup=kb.get_slots_keyboard(slots),
        parse_mode="Markdown"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("select_time:"), BookingStates.choosing_time)
async def process_time(callback: CallbackQuery, state: FSMContext):
    time_str = callback.data.split(":")[1]
    
    await state.update_data(booking_time=time_str)
    await state.set_state(BookingStates.entering_name)
    
    # Для ввода имени убираем inline-клавиатуру и отправляем новое сообщение
    await callback.message.delete()
    await callback.message.answer(
        "Пожалуйста, введите ваше имя для записи:",
        reply_markup=ReplyKeyboardRemove()
    )
    await callback.answer()

@router.message(BookingStates.entering_name, F.text)
async def process_name(message: Message, state: FSMContext):
    client_name = message.text.strip()
    if len(client_name) < 2:
        await message.answer("Имя слишком короткое. Введите настоящее имя:")
        return
        
    await state.update_data(client_name=client_name)
    await state.set_state(BookingStates.entering_phone)
    
    await message.answer(
        "Пожалуйста, предоставьте ваш номер телефона.\n"
        "Вы можете отправить его кнопкой ниже или ввести вручную в формате +79XXXXXXXXX:",
        reply_markup=kb.get_phone_keyboard()
    )

@router.message(BookingStates.entering_phone)
async def process_phone(message: Message, state: FSMContext):
    phone = ""
    if message.contact:
        phone = message.contact.phone_number
    elif message.text:
        text = message.text.strip()
        if text == "❌ Отменить запись":
            await state.clear()
            await message.answer("Процесс записи отменен.", reply_markup=kb.get_main_menu())
            return
        # Простая проверка телефона
        if text.startswith("+") and text[1:].isdigit() or text.isdigit():
            phone = text
        else:
            await message.answer("Некорректный формат телефона. Введите номер в формате +79XXXXXXXXX:")
            return
            
    await state.update_data(client_phone=phone)
    await state.set_state(BookingStates.confirming)
    
    data = await state.get_data()
    
    summary = (
        "📋 **Пожалуйста, проверьте детали записи:**\n\n"
        f"✂️ **Услуга:** {data['service_name']} ({data['service_price']} руб.)\n"
        f"💈 **Мастер:** {data['master_name']}\n"
        f"📅 **Дата:** {data['formatted_date']}\n"
        f"🕒 **Время:** {data['booking_time']}\n"
        f"👤 **Имя:** {data['client_name']}\n"
        f"📱 **Телефон:** {data['client_phone']}\n\n"
        "Все верно?"
    )
    
    # Убираем клавиатуру с кнопкой телефона отправкой нового сообщения с инлайн-кнопками
    await message.answer("Сводка записи подготовлена. Подтвердите её ниже:", reply_markup=ReplyKeyboardRemove())
    await message.answer(summary, reply_markup=kb.get_confirm_keyboard(), parse_mode="Markdown")

@router.callback_query(F.data.startswith("confirm_booking:"), BookingStates.confirming)
async def process_confirm(callback: CallbackQuery, state: FSMContext):
    decision = callback.data.split(":")[1]
    
    if decision == "yes":
        data = await state.get_data()
        
        # Создаем запись в БД
        booking = await db.create_booking(
            user_id=callback.from_user.id,
            client_name=data['client_name'],
            client_phone=data['client_phone'],
            service_id=data['service_id'],
            master_id=data['master_id'],
            date_str=data['booking_date'],
            time_str=data['booking_time']
        )
        
        if booking:
            await callback.message.edit_text(
                "🎉 **Вы успешно записаны!**\n\n"
                f"📝 **Код записи:** #{booking['id']}\n"
                f"✂️ **Услуга:** {data['service_name']}\n"
                f"💈 **Мастер:** {booking['master_name']}\n"
                f"📅 **Дата:** {data['formatted_date']}\n"
                f"🕒 **Время:** {data['booking_time']}\n\n"
                "Ждем вас в назначенное время!",
                parse_mode="Markdown"
            )
            
            # Отправляем уведомление мастеру, если его Telegram ID привязан
            if booking['master_tg_id']:
                try:
                    await callback.bot.send_message(
                        chat_id=booking['master_tg_id'],
                        text=(
                            f"🔔 **Новая запись к вам!**\n\n"
                            f"👤 **Клиент:** {data['client_name']} ({data['client_phone']})\n"
                            f"✂️ **Услуга:** {data['service_name']}\n"
                            f"📅 **Дата:** {data['formatted_date']}\n"
                            f"🕒 **Время:** {data['booking_time']}"
                        ),
                        parse_mode="Markdown"
                    )
                except Exception as e:
                    # Игнорируем ошибку отправки, если бот заблокирован или чат не начат
                    print(f"Failed to notify master {booking['master_tg_id']}: {e}")
        else:
            await callback.message.edit_text(
                "❌ К сожалению, это время уже заняли, пока вы заполняли форму. Пожалуйста, попробуйте записаться на другое время."
            )
    else:
        await callback.message.edit_text("Запись отменена.")
        
    await state.clear()
    await callback.message.answer("Вы вернулись в главное меню.", reply_markup=kb.get_main_menu())
    await callback.answer()
