from aiogram.fsm.state import State, StatesGroup


class OrderForm(StatesGroup):
    waiting_for_pickup = State()       # Ввод или отправка геопозиции точки А
    waiting_for_dropoff = State()      # Ввод точки Б
    choosing_tariff = State()          # Выбор тарифа
    choosing_options = State()         # Выбор пожеланий (детское кресло, багаж и т.д.)
    entering_promo = State()           # Ввод промокода
    choosing_payment = State()         # Выбор способа оплаты
    confirming_order = State()         # Финальное подтверждение заказа


class PromoForm(StatesGroup):
    waiting_for_code = State()         # Ввод промокода в профиле


class FavoriteForm(StatesGroup):
    waiting_for_title = State()        # Название места (Дом, Работа)
    waiting_for_address = State()      # Адрес


class FeedbackForm(StatesGroup):
    waiting_for_stars = State()        # Оценка 1-5 звезд
    waiting_for_comment = State()      # Отзыв
    waiting_for_cancel_reason = State() # Причина отмены
