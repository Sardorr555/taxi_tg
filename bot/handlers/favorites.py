import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

from bot.database.models import User, FavoriteAddress
from bot.states.order_states import FavoriteForm, OrderForm
from bot.services.geocoding import forward_geocode
from bot.keyboards.inline import get_favorites_keyboard
from bot.keyboards.reply import get_main_reply_keyboard

logger = logging.getLogger(__name__)

router = Router(name="favorites_router")


@router.message(F.text == "⭐️ Избранные адреса")
async def show_favorites(message: Message, db_user: User, session: AsyncSession):
    """Displays user's saved favorite addresses."""
    stmt = select(FavoriteAddress).where(FavoriteAddress.user_id == db_user.id)
    res = await session.execute(stmt)
    favorites = list(res.scalars().all())

    if not favorites:
        text = (
            "⭐️ <b>У вас пока нет сохраненных адресов.</b>\n\n"
            "Добавьте «Дом», «Работу» или «Спортзал», чтобы заказывать такси в один клик!"
        )
    else:
        text = "⭐️ <b>Ваши сохраненные адреса:</b>\n<i>Нажмите на адрес, чтобы заказать поездку:</i>"

    await message.answer(
        text=text,
        reply_markup=get_favorites_keyboard(favorites),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "add_new_favorite")
async def start_add_favorite(callback: CallbackQuery, state: FSMContext):
    """Starts adding new favorite address."""
    await callback.answer()
    await state.set_state(FavoriteForm.waiting_for_title)
    await callback.message.answer(
        "🏷 Введите название места (например: <b>Дом</b>, <b>Работа</b>, <b>Спортзал</b>):",
        parse_mode="HTML",
    )


@router.message(FavoriteForm.waiting_for_title, F.text)
async def process_favorite_title(message: Message, state: FSMContext):
    """Processes favorite title and asks for address."""
    title = message.text.strip()
    await state.update_data(fav_title=title)
    await state.set_state(FavoriteForm.waiting_for_address)
    await message.answer(f"📍 Введите точный адрес для «<b>{title}</b>»:", parse_mode="HTML")


@router.message(FavoriteForm.waiting_for_address, F.text)
async def process_favorite_address(message: Message, state: FSMContext, session: AsyncSession, db_user: User):
    """Geocodes and saves favorite address."""
    address_text = message.text.strip()
    data = await state.get_data()
    title = data.get("fav_title", "Мой адрес")
    await state.clear()

    geocode = await forward_geocode(address_text)
    lat = geocode["lat"] if geocode else None
    lon = geocode["lon"] if geocode else None

    icon = "🏠" if "дом" in title.lower() else ("💼" if "раб" in title.lower() else "📍")

    fav = FavoriteAddress(
        user_id=db_user.id,
        title=title,
        address=address_text,
        lat=lat,
        lon=lon,
        icon=icon,
    )
    session.add(fav)
    await session.commit()

    await message.answer(
        f"✅ Адрес «<b>{title}</b>» ({address_text}) успешно сохранен в Избранное!",
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("delete_favorite:"))
async def on_delete_favorite(callback: CallbackQuery, session: AsyncSession, db_user: User):
    """Deletes a favorite address."""
    fav_id = int(callback.data.split(":")[1])
    stmt = delete(FavoriteAddress).where(FavoriteAddress.id == fav_id, FavoriteAddress.user_id == db_user.id)
    await session.execute(stmt)
    await session.commit()

    await callback.answer("Адрес удален из Избранного.")

    # Refresh list
    stmt_favs = select(FavoriteAddress).where(FavoriteAddress.user_id == db_user.id)
    res = await session.execute(stmt_favs)
    favorites = list(res.scalars().all())
    await callback.message.edit_reply_markup(reply_markup=get_favorites_keyboard(favorites))


@router.callback_query(F.data.startswith("use_favorite:"))
async def on_use_favorite(callback: CallbackQuery, session: AsyncSession, state: FSMContext):
    """Uses favorite address as destination for quick order."""
    fav_id = int(callback.data.split(":")[1])
    stmt = select(FavoriteAddress).where(FavoriteAddress.id == fav_id)
    res = await session.execute(stmt)
    fav = res.scalar_one_or_none()

    if not fav:
        await callback.answer("Адрес не найден.")
        return

    await callback.answer()
    await state.clear()
    await state.set_state(OrderForm.waiting_for_pickup)
    await state.update_data(
        prefilled_dropoff=fav.address,
        prefilled_dropoff_lat=fav.lat,
        prefilled_dropoff_lon=fav.lon,
        selected_tariff="economy",
        selected_options=[],
        payment_method="cash",
    )

    await callback.message.answer(
        f"🏁 Назначение: <b>{fav.title} ({fav.address})</b>\n\n"
        f"📍 <b>Откуда вас забрать?</b> Отправьте адрес посадки текстом или нажмите кнопку геолокации:",
        parse_mode="HTML",
    )
