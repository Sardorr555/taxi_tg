import math
from typing import Dict, Any, Optional, List
from bot.database.models import Tariff, PromoCode

# Surcharges for optional add-ons
OPTIONS_PRICING = {
    "child_seat": {"name": "Детское кресло", "price": 100.0, "icon": "👶"},
    "pet": {"name": "Перевозка питомца", "price": 150.0, "icon": "🐕"},
    "ac": {"name": "Кондиционер", "price": 50.0, "icon": "❄️"},
    "trunk": {"name": "Пустой багажник", "price": 100.0, "icon": "🧳"},
    "nonsmoking": {"name": "Некурящий салон", "price": 0.0, "icon": "🚭"},
    "quiet": {"name": "Тихая поездка", "price": 0.0, "icon": "🤫"},
}


def calculate_haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculates great-circle distance between two points in km, with a road routing multiplier factor."""
    R = 6371.0  # Earth radius in kilometers

    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    direct_km = R * c

    # Road tortuosity factor: real road distance is usually 1.25x - 1.35x longer than straight line
    road_km = max(0.5, direct_km * 1.3)
    return round(road_km, 1)


def estimate_duration_minutes(distance_km: float) -> int:
    """Estimates trip duration in minutes based on urban average speeds (~25 km/h + traffic/lights)."""
    # approx 2.4 minutes per km + 3 minutes initial boarding/stoplights
    est = round(distance_km * 2.4 + 3)
    return max(5, est)


def calculate_order_price(
    tariff: Tariff,
    distance_km: float,
    duration_min: int,
    selected_options: Optional[List[str]] = None,
    promo: Optional[PromoCode] = None,
) -> Dict[str, Any]:
    """Calculates breakdown and final price for an order."""
    base_cost = tariff.base_price + (distance_km * tariff.per_km_price) + (duration_min * tariff.per_minute_price)
    tariff_price = max(tariff.min_price, base_cost)

    # Extra options
    options_cost = 0.0
    if selected_options:
        for opt in selected_options:
            if opt in OPTIONS_PRICING:
                options_cost += OPTIONS_PRICING[opt]["price"]

    subtotal = round(tariff_price + options_cost, 0)

    # Promo discount
    discount = 0.0
    if promo and promo.is_active:
        if subtotal >= promo.min_order_amount:
            if promo.discount_percent > 0:
                discount = subtotal * (promo.discount_percent / 100.0)
            elif promo.discount_fixed > 0:
                discount = promo.discount_fixed
            
            # Max discount cannot exceed 70% of ride
            discount = min(discount, subtotal * 0.70)
            discount = round(discount, 0)

    final_price = max(tariff.min_price, round(subtotal - discount, 0))

    return {
        "tariff_code": tariff.code,
        "tariff_name": tariff.name,
        "distance_km": distance_km,
        "duration_min": duration_min,
        "subtotal": subtotal,
        "options_cost": options_cost,
        "discount": discount,
        "final_price": final_price,
    }
