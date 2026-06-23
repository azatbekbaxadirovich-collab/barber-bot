from aiogram.fsm.state import StatesGroup, State

class BookingStates(StatesGroup):
    choosing_service = State()
    choosing_master = State()
    choosing_date = State()
    choosing_time = State()
    entering_name = State()
    entering_phone = State()
    confirming = State()

class MasterRegStates(StatesGroup):
    entering_secret = State()
    choosing_profile_link = State()
    choosing_existing_name = State()
    entering_new_name = State()
    entering_new_desc = State()
