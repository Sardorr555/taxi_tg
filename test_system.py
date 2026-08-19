import asyncio
import sys

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

from bot.database.db import init_db, async_session, get_or_create_user, get_active_tariffs, get_promo_code
from bot.services.pricing import calculate_haversine_distance, estimate_duration_minutes, calculate_order_price
from bot.services.order_service import create_new_order, assign_simulated_driver, update_order_status, get_active_order_for_user
from bot.database.models import OrderStatus


async def run_tests():
    print("========================================")
    print("🚕 Запуск тестов клиентской части такси-бота...")
    print("========================================")

    # 1. Test DB Init
    print("[1/5] Проверка инициализации БД...")
    await init_db()
    print("  -> База данных и таблицы успешно созданы и наполнены.")

    async with async_session() as session:
        # 2. Test User & Tariffs
        print("[2/5] Проверка пользователей и тарифов...")
        user = await get_or_create_user(session, telegram_id=999999999, username="test_passenger", full_name="Иван Тестовый")
        assert user.id is not None
        print(f"  -> Пользователь создан: id={user.id}, имя={user.full_name}, баланс={user.bonus_balance}₽")

        tariffs = await get_active_tariffs(session)
        assert len(tariffs) >= 4
        print(f"  -> Загружено активных тарифов: {len(tariffs)} ({', '.join(t.name for t in tariffs)})")

        # 3. Test Pricing & Promo
        print("[3/5] Проверка расчета стоимости и промокодов...")
        dist = calculate_haversine_distance(55.7558, 37.6173, 55.7512, 37.6534)
        dur = estimate_duration_minutes(dist)
        print(f"  -> Дистанция: {dist} км, Время: {dur} мин")

        promo = await get_promo_code(session, "START10")
        assert promo is not None
        print(f"  -> Промокод START10 найден: скидка {promo.discount_percent}%")

        pricing = calculate_order_price(tariffs[0], dist, dur, selected_options=["child_seat", "ac"], promo=promo)
        print(f"  -> Расчет заказа (Эконом + опции + скидка): {pricing['subtotal']}₽ - {pricing['discount']}₽ = {pricing['final_price']}₽")

        # 4. Test Order Creation
        print("[4/5] Проверка создания заказа...")
        order = await create_new_order(
            session=session,
            user=user,
            pickup_address="ул. Тверская, д. 7",
            dropoff_address="Красная площадь, д. 1",
            tariff_code="comfort",
            pickup_coords=(55.758, 37.613),
            dropoff_coords=(55.753, 37.620),
            options=["child_seat"],
            payment_method="cash",
            promo_code_str="START10",
        )
        print(f"  -> Создан заказ #{order.order_number}: {order.pickup_address} -> {order.dropoff_address}, сумма={order.final_price}₽, статус={order.status}")

        # 5. Test Driver Assignment & Simulation
        print("[5/5] Проверка симуляции водителя...")
        order_assigned = await assign_simulated_driver(session, order.id)
        assert order_assigned.status == OrderStatus.ACCEPTED.value
        print(f"  -> Водитель назначен: {order_assigned.driver_name} ({order_assigned.driver_car}, {order_assigned.driver_plate}), статус={order_assigned.status}")

        order_done = await update_order_status(session, order.id, OrderStatus.COMPLETED)
        assert order_done.status == OrderStatus.COMPLETED.value
        print(f"  -> Заказ успешно завершен! Итоговый статус: {order_done.status}")

    print("========================================")
    print("✅ ВСЕ ТЕСТЫ УСПЕШНО ПРОЙДЕНЫ!")
    print("========================================")


if __name__ == "__main__":
    asyncio.run(run_tests())
