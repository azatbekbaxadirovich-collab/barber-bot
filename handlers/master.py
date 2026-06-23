from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from config import MASTER_SECRET_CODE
import database as db
import keyboards as kb
from states import MasterRegStates

router = Router()

@router.message(Command("register_master"))
async def cmd_register_master(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(MasterRegStates.entering_secret)
    await message.answer(
        "🔐 **Регистрация мастера**\n\n"
        "Пожалуйста, введите секретный код для регистрации:",
        reply_markup=ReplyKeyboardRemove(),
        parse_mode="Markdown"
    )

@router.message(Command("cancel"), MasterRegStates())
async def cmd_cancel_master_reg(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Регистрация мастера отменена.", reply_markup=kb.get_main_menu())

@router.message(MasterRegStates.entering_secret, F.text)
async def process_secret(message: Message, state: FSMContext):
    code = message.text.strip()
    if code != MASTER_SECRET_CODE:
        await message.answer(
            "❌ Неверный секретный код!\n"
            "Пожалуйста, попробуйте еще раз или введите /cancel для отмены."
        )
        return
        
    await state.set_state(MasterRegStates.choosing_profile_link)
    await message.answer(
        "✅ Секретный код верен!\n\n"
        "Выберите действие:\n"
        "• **Привязать к существующему** — если администратор уже добавил вас в список мастеров.\n"
        "• **Создать новый профиль** — если вас ещё нет в базе данных.",
        reply_markup=kb.get_master_reg_choice(),
        parse_mode="Markdown"
    )

@router.callback_query(F.data == "master_reg:link", MasterRegStates.choosing_profile_link)
async def process_reg_link(callback: CallbackQuery, state: FSMContext):
    masters = await db.get_masters()
    unlinked_masters = [m for m in masters if not m['telegram_id']]
    
    if not unlinked_masters:
        await callback.message.edit_text(
            "❌ В базе данных нет профилей без привязанного Telegram.\n"
            "Пожалуйста, выберите **Создать новый профиль**:",
            reply_markup=kb.get_master_reg_choice()
        )
        await callback.answer()
        return
        
    await state.set_state(MasterRegStates.choosing_existing_name)
    await callback.message.edit_text(
        "Выберите ваш профиль из списка свободных мастеров:",
        reply_markup=kb.get_unlinked_masters_keyboard(unlinked_masters)
    )
    await callback.answer()

@router.callback_query(F.data.startswith("link_master_profile:"), MasterRegStates.choosing_existing_name)
async def process_link_profile(callback: CallbackQuery, state: FSMContext):
    master_name = callback.data.split(":")[1]
    telegram_id = callback.from_user.id
    
    success = await db.link_master_telegram(telegram_id, master_name)
    if success:
        await callback.message.edit_text(
            f"🎉 **Готово!**\n\n"
            f"Ваш Telegram привязан к профилю мастера **{master_name}**.\n"
            f"Теперь вы будете получать уведомления в этот чат при записи клиентов к вам!",
            parse_mode="Markdown"
        )
        await state.clear()
        await callback.message.answer("Вы вернулись в меню.", reply_markup=kb.get_main_menu())
    else:
        await callback.message.edit_text(
            "❌ Возникла ошибка при привязке профиля. Попробуйте еще раз или создайте новый профиль:",
            reply_markup=kb.get_master_reg_choice()
        )
        await state.set_state(MasterRegStates.choosing_profile_link)
        
    await callback.answer()

@router.callback_query(F.data == "master_reg:new", MasterRegStates.choosing_profile_link)
async def process_reg_new(callback: CallbackQuery, state: FSMContext):
    await state.set_state(MasterRegStates.entering_new_name)
    await callback.message.delete()
    await callback.message.answer(
        "Введите ваше имя (так оно будет показываться клиентам в меню выбора мастера):"
    )
    await callback.answer()

@router.message(MasterRegStates.entering_new_name, F.text)
async def process_new_name(message: Message, state: FSMContext):
    name = message.text.strip()
    if len(name) < 2:
        await message.answer("Имя мастера слишком короткое. Введите нормальное имя:")
        return
        
    await state.update_data(new_master_name=name)
    await state.set_state(MasterRegStates.entering_new_desc)
    await message.answer(
        f"Имя мастера: **{name}**\n\n"
        "Теперь напишите краткое описание вашей специализации (например: 'Барбер со стажем 3 года. Делаю отличные фейды').\n"
        "Напишите **пропустить**, если хотите оставить описание пустым.",
        parse_mode="Markdown"
    )

@router.message(MasterRegStates.entering_new_desc, F.text)
async def process_new_desc(message: Message, state: FSMContext):
    desc_input = message.text.strip()
    description = None if desc_input.lower() in ["пропустить", "propustit", "skip"] else desc_input
    
    data = await state.get_data()
    name = data['new_master_name']
    telegram_id = message.from_user.id
    
    success = await db.register_new_master(
        telegram_id=telegram_id,
        name=name,
        description=description
    )
    
    if success:
        desc_text = f"\n📝 Описание: {description}" if description else ""
        await message.answer(
            f"🎉 **Регистрация успешно завершена!**\n\n"
            f"Вы добавлены как новый мастер:\n"
            f"💈 Имя: **{name}**{desc_text}\n\n"
            f"Теперь клиенты смогут выбирать вас при записи, а вы будете получать уведомления в этот чат!",
            reply_markup=kb.get_main_menu(),
            parse_mode="Markdown"
        )
        await state.clear()
    else:
        # Может быть, если telegram_id уже привязан к кому-то
        await message.answer(
            "❌ Вы не можете зарегистрироваться как новый мастер, так как ваш Telegram ID уже привязан к существующему мастеру в базе данных.\n"
            "Если вам нужно изменить привязку, обратитесь к администратору.",
            reply_markup=kb.get_main_menu()
        )
        await state.clear()
