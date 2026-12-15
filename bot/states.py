from aiogram.fsm.state import State, StatesGroup


class OrderFlow(StatesGroup):
    browsing_menu = State()
    viewing_cart = State()
    # Наступні кроки підключимо одразу після кошика:
    # choosing_delivery_type = State()
    # entering_address = State()
    # entering_phone = State()
    # confirming_order = State()