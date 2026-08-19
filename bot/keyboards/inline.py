from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
)
from bot.config import settings
from bot.database.models import Tariff, FavoriteAddress, OrderStatus
from bot.services.pricing import OPTIONS_PRICING


def get_welcome_inline_keyboard() -> InlineKeyboardMarkup:
    """Welcome inline keyboard with WebApp button."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🚖 Заказать такси на карте (Web App)",
                    web_app=WebAppInfo(url=settings.WEBAPP_URL),
                )
            ],
            [
                InlineKeyboardButton(
                    text="⚡️ Заказать в чате",
                    callback_data="start_chat_order",
                ),
                InlineKeyboardButton(
                    text="🎁 Получить бонус",
                    callback_data="view_promo_section",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="📖 Как это работает",
                    callback_data="faq_help",
                )
            ]
        ]
    )


def get_tariffs_keyboard(
    tariffs: list[Tariff],
    current_tariff: str = "economy"
) -> InlineKeyboardMarkup:
    """Keyboard for tariff selection."""
    buttons = []
    for t in tariffs:
        is_selected = "✅ " if t.code == current_tariff else ""
        text = f"{is_selected}{t.icon} {t.name} (от {int(t.min_price)} ₽)"
        buttons.append([InlineKeyboardButton(text=text, callback_data=f"select_tariff:{t.code}")])

    buttons.append([
        InlineKeyboardButton(text="➡️ Далее: Пожелания и Оплата", callback_data="confirm_tariff_next")
    ])
    buttons.append([
        InlineKeyboardButton(text="❌ Отменить заказ", callback_data="cancel_order_flow")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_options_keyboard(selected_options: list[str]) -> InlineKeyboardMarkup:
    """Toggle keyboard for ride options/wishes."""
    buttons = []
    for opt_key, opt_data in OPTIONS_PRICING.items():
        is_checked = "✅ " if opt_key in selected_options else "⬜ "
        price_str = f" (+{int(opt_data['price'])}₽)" if opt_data['price'] > 0 else ""
        text = f"{is_checked}{opt_data['icon']} {opt_data['name']}{price_str}"
        buttons.append([InlineKeyboardButton(text=text, callback_data=f"toggle_option:{opt_key}")])

    buttons.append([
        InlineKeyboardButton(text="💳 Выбрать способ оплаты", callback_data="goto_payment_selection")
    ])
    buttons.append([
        InlineKeyboardButton(text="🔙 Назад к тарифам", callback_data="back_to_tariffs")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_payment_methods_keyboard(selected_method: str = "cash") -> InlineKeyboardMarkup:
    """Payment methods keyboard."""
    methods = [
        ("cash", "💵 Наличными водителю"),
        ("card", "💳 Банковская карта"),
        ("sbp", "📱 СБП (по QR / переводом)"),
        ("stars", "⭐️ Telegram Stars"),
    ]
    buttons = []
    for code, title in methods:
        check = "✅ " if code == selected_method else ""
        buttons.append([InlineKeyboardButton(text=f"{check}{title}", callback_data=f"select_payment:{code}")])

    buttons.append([
        InlineKeyboardButton(text="➡️ Перейти к подтверждению", callback_data="goto_order_summary")
    ])
    buttons.append([
        InlineKeyboardButton(text="🔙 Назад к пожеланиям", callback_data="back_to_options")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_order_confirmation_keyboard(has_promo: bool = False) -> InlineKeyboardMarkup:
    """Order confirmation inline keyboard."""
    promo_btn_text = "🎟 Промокод применен ✅" if has_promo else "🎟 Ввести промокод"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🚀 ПОДТВЕРДИТЬ И ВЫЗВАТЬ ТАКСИ", callback_data="execute_order")
            ],
            [
                InlineKeyboardButton(text=promo_btn_text, callback_data="enter_promo_for_order"),
                InlineKeyboardButton(text="📝 Комментарий", callback_data="add_order_comment"),
            ],
            [
                InlineKeyboardButton(text="⚙️ Изменить тариф", callback_data="back_to_tariffs"),
                InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_order_flow"),
            ]
        ]
    )


def get_active_order_keyboard(order_id: int, status: str) -> InlineKeyboardMarkup:
    """Keyboard for tracking an active order."""
    buttons = []

    if status in [OrderStatus.CREATED.value, OrderStatus.ACCEPTED.value, OrderStatus.ARRIVED.value, OrderStatus.IN_PROGRESS.value]:
        buttons.append([
            InlineKeyboardButton(text="🔄 Обновить статус", callback_data=f"refresh_order:{order_id}"),
            InlineKeyboardButton(text="📞 Связь с водителем", callback_data=f"call_driver:{order_id}"),
        ])
        
        # Test simulation control (allows testing the driver flow directly inside bot)
        buttons.append([
            InlineKeyboardButton(text="⚡️ Тест: Симулировать движение водителя", callback_data=f"simulate_driver:{order_id}")
        ])

        buttons.append([
            InlineKeyboardButton(text="❌ Отменить поездку", callback_data=f"cancel_trip:{order_id}")
        ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_rating_keyboard(order_id: int) -> InlineKeyboardMarkup:
    """Rating stars 1-5 keyboard."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⭐️ 1", callback_data=f"rate_order:{order_id}:1"),
                InlineKeyboardButton(text="⭐️ 2", callback_data=f"rate_order:{order_id}:2"),
                InlineKeyboardButton(text="⭐️ 3", callback_data=f"rate_order:{order_id}:3"),
                InlineKeyboardButton(text="⭐️ 4", callback_data=f"rate_order:{order_id}:4"),
                InlineKeyboardButton(text="⭐️ 5", callback_data=f"rate_order:{order_id}:5"),
            ],
            [
                InlineKeyboardButton(text="Пропустить оценку", callback_data=f"rate_order:{order_id}:0")
            ]
        ]
    )


def get_favorites_keyboard(favorites: list[FavoriteAddress]) -> InlineKeyboardMarkup:
    """Keyboard displaying user's favorite locations."""
    buttons = []
    for fav in favorites:
        buttons.append([
            InlineKeyboardButton(
                text=f"{fav.icon} {fav.title}: {fav.address[:25]}...",
                callback_data=f"use_favorite:{fav.id}"
            ),
            InlineKeyboardButton(
                text="🗑",
                callback_data=f"delete_favorite:{fav.id}"
            )
        ])

    buttons.append([
        InlineKeyboardButton(text="➕ Добавить новый адрес", callback_data="add_new_favorite")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_repeat_order_keyboard(order_id: int) -> InlineKeyboardMarkup:
    """Keyboard for re-ordering previous trip."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔁 Повторить эту поездку", callback_data=f"repeat_order:{order_id}")
            ]
        ]
    )
