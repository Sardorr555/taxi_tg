import asyncio
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import uuid
from app.config import settings
from app.services.localization import i18n
from app.utils.geo import validate_coordinates, make_geography_point
from app.database.models import (
    Base, User, Driver, Order, OrderStatusHistory, OrderNotification, Referral
)
from app.bot.keyboards import (
    get_contact_keyboard,
    get_language_keyboard,
    get_main_menu_keyboard,
    get_location_keyboard,
    get_cancel_order_inline_keyboard
)


def test_localization():
    assert i18n.get("btn_order_taxi", lang="ru") == "🚕 Вызвать такси"
    assert i18n.get("btn_order_taxi", lang="uz") == "🚕 Такси чақириш"
    assert i18n.get("btn_invite_friend", lang="ru") == "👥 Пригласить друга"
    assert i18n.get("btn_invite_friend", lang="uz") == "👥 Дўстни таклиф қилиш"
    assert i18n.get("btn_become_driver", lang="ru") == "🚗 Стать водителем"
    assert i18n.get("btn_become_driver", lang="uz") == "🚗 Ҳайдовчи бўлиш"
    
    # Check status texts
    assert i18n.get_status_text("searching", lang="ru") == "Поиск водителя"
    assert i18n.get_status_text("searching", lang="uz") == "Ҳайдовчи қидирилмоқда"
    
    # Check notification formatting
    notif_ru = i18n.get("notification_order_accepted", lang="ru", driver_name="Алишер", driver_phone="+998901234567")
    assert "Алишер" in notif_ru
    assert "+998901234567" in notif_ru
    print(" Localization tests: PASSED")


def test_geo_utils():
    assert validate_coordinates(41.311, 69.279) is True
    assert validate_coordinates(91.0, 50.0) is False
    assert validate_coordinates(-95.0, 50.0) is False
    assert validate_coordinates(50.0, 185.0) is False
    assert validate_coordinates(50.0, -185.0) is False

    point = make_geography_point(longitude=69.279, latitude=41.311)
    assert "POINT(69.279" in str(point.data)
    print(" Geo utils tests: PASSED")


def test_keyboards():
    kb_contact_ru = get_contact_keyboard("ru")
    assert kb_contact_ru.keyboard[0][0].request_contact is True

    kb_lang = get_language_keyboard()
    assert len(kb_lang.inline_keyboard[0]) == 2
    assert kb_lang.inline_keyboard[0][0].callback_data == "lang_uz"
    assert kb_lang.inline_keyboard[0][1].callback_data == "lang_ru"

    kb_menu_ru = get_main_menu_keyboard("ru")
    assert kb_menu_ru.keyboard[0][0].text == "🚕 Вызвать такси"

    kb_menu_uz = get_main_menu_keyboard("uz")
    assert kb_menu_uz.keyboard[0][0].text == "🚕 Такси чақириш"

    kb_loc = get_location_keyboard("ru")
    assert kb_loc.keyboard[0][0].request_location is True

    kb_cancel = get_cancel_order_inline_keyboard("ru")
    assert kb_cancel.inline_keyboard[0][0].callback_data == "cancel_active_order"
    print(" Keyboard generation tests: PASSED")


def test_models():
    # Verify model tables and metadata
    tables = Base.metadata.tables
    assert "users" in tables
    assert "drivers" in tables
    assert "orders" in tables
    assert "order_status_history" in tables
    assert "order_notifications" in tables
    assert "referrals" in tables

    # Verify orders table indexes
    indexes = {idx.name: idx for idx in tables["orders"].indexes}
    assert "one_active_order_per_client" in indexes
    assert "one_active_order_per_driver" in indexes
    print(" Model and Index definition tests: PASSED")


async def test_geocoding_async():
    from app.services.geocoding import GeocodingService
    address, city = await GeocodingService.reverse_geocode(41.2995, 69.2401, lang="ru")
    assert address is not None
    assert city is not None
    print(f" Geocoding resolution test: PASSED (City: {city}, Address: {address})")


if __name__ == "__main__":
    test_localization()
    test_geo_utils()
    test_keyboards()
    test_models()
    asyncio.run(test_geocoding_async())
    print("\n All unit validations successfully completed!")
