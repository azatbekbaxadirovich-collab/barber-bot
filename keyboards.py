import datetime
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder

def get_main_menu() -> ReplyKeyboardMarkup:
    """Генерирует главное меню бота."""
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="📅 Записаться"),
        KeyboardButton(text="👤 Мои записи")
    )
    builder.row(
        KeyboardButton(text="✂️ Услуги и цены"),
        KeyboardButton(text="💈 Наши мастера")
    )
    builder.row(
        KeyboardButton(text="📍 Контакты")
    )
    return builder.as_markup(resize_keyboard=True)

def get_services_keyboard(services) -> InlineKeyboardMarkup:
    """Генерирует клавиатуру со списком услуг."""
    builder = InlineKeyboardBuilder()
    for service in services:
        builder.button(
            text=f"{service['name']} ({service['price']} руб.)",
            callback_data=f"select_service:{service['id']}"
        )
    builder.adjust(1) # Кнопки в один столбец
    return builder.as_markup()

def get_masters_keyboard(masters, show_any: bool = True) -> InlineKeyboardMarkup:
    """Генерирует клавиатуру со списком мастеров."""
    builder = InlineKeyboardBuilder()
    for master in masters:
        builder.button(
            text=master['name'],
            callback_data=f"select_master:{master['id']}"
        )
    if show_any:
        builder.button(
            text="💈 Любой свободный мастер",
            callback_data="select_master:0"
        )
    builder.adjust(1)
    return builder.as_markup()

def get_dates_keyboard() -> InlineKeyboardMarkup:
    """Генерирует клавиатуру выбора дат на ближайшие 7 дней."""
    builder = InlineKeyboardBuilder()
    now = datetime.datetime.now()
    
    # Дни недели на русском
    weekdays = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    
    for i in range(7):
        date = now + datetime.timedelta(days=i)
        date_str = date.strftime("%Y-%m-%d")
        
        # Названия для сегодня/завтра
        if i == 0:
            day_name = "Сегодня"
        elif i == 1:
            day_name = "Завтра"
        else:
            day_name = f"{weekdays[date.weekday()]} ({date.strftime('%d.%m')})"
            
        builder.button(text=day_name, callback_data=f"select_date:{date_str}")
        
    builder.adjust(2) # Две кнопки в строке
    return builder.as_markup()

def get_slots_keyboard(slots) -> InlineKeyboardMarkup:
    """Генерирует клавиатуру свободных временных слотов."""
    builder = InlineKeyboardBuilder()
    for slot in slots:
        builder.button(text=slot, callback_data=f"select_time:{slot}")
    
    builder.adjust(3) # Три кнопки в строке
    return builder.as_markup()

def get_phone_keyboard() -> ReplyKeyboardMarkup:
    """Клавиатура для отправки телефона."""
    builder = ReplyKeyboardBuilder()
    builder.button(text="📱 Поделиться контактом", request_contact=True)
    builder.button(text="❌ Отменить запись")
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)

def get_confirm_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура подтверждения записи."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_booking:yes"),
        InlineKeyboardButton(text="❌ Отмена", callback_data="confirm_booking:no")
    )
    return builder.as_markup()

def get_cancel_booking_keyboard(booking_id: int) -> InlineKeyboardMarkup:
    """Кнопка для отмены конкретной записи."""
    builder = InlineKeyboardBuilder()
    builder.button(text="❌ Отменить эту запись", callback_data=f"cancel_booking:{booking_id}")
    return builder.as_markup()

# --- Клавиатуры для мастеров ---

def get_master_reg_choice() -> InlineKeyboardMarkup:
    """Выбор способа регистрации мастера."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🔗 Привязать к существующему", callback_data="master_reg:link"),
        InlineKeyboardButton(text="➕ Создать новый профиль", callback_data="master_reg:new")
    )
    return builder.as_markup()

def get_unlinked_masters_keyboard(masters) -> InlineKeyboardMarkup:
    """Вывод мастеров, у которых еще нет telegram_id."""
    builder = InlineKeyboardBuilder()
    for master in masters:
        if not master['telegram_id']:
            builder.button(
                text=master['name'],
                callback_data=f"link_master_profile:{master['name']}"
            )
    builder.adjust(1)
    return builder.as_markup()
