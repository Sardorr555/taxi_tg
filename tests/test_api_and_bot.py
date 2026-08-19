import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.main import app
from app.bot.bot_instance import create_bot, create_dispatcher
from app.config import settings


def test_fastapi_app_structure():
    client = TestClient(app)
    # Check routes
    routes = [route.path for route in app.routes]
    print(f"Registered routes: {routes}")
    assert "/health" in routes
    assert "/users/{telegram_id}" in routes
    assert "/users/{telegram_id}/language" in routes
    assert "/drivers" in routes
    assert "/drivers/location" in routes
    assert "/drivers/status" in routes
    assert "/drivers/orders" in routes
    assert "/orders" in routes
    assert "/orders/{order_id}" in routes
    assert "/orders/{order_id}/accept" in routes
    assert "/orders/{order_id}/arrived" in routes
    assert "/orders/{order_id}/complete" in routes
    assert "/orders/{order_id}/cancel" in routes
    print(" FastAPI route registration tests: PASSED")


def test_bot_setup():
    bot = create_bot("123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ_1234567")
    dp = create_dispatcher(bot)
    assert dp is not None
    assert len(dp.sub_routers) >= 1
    print(" Bot Dispatcher and Router hierarchy tests: PASSED")


if __name__ == "__main__":
    test_fastapi_app_structure()
    test_bot_setup()
    print("\n All API & Bot structure tests successfully completed!")
