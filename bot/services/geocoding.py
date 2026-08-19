import aiohttp
import asyncio
import logging
import math
from typing import Optional, Tuple, Dict, Any

logger = logging.getLogger(__name__)

# Simple in-memory cache for geocoding queries
_geocode_cache: Dict[str, Any] = {}
_reverse_cache: Dict[str, str] = {}


async def reverse_geocode(lat: float, lon: float) -> str:
    """Converts latitude and longitude into a readable Russian address string using OSM Nominatim."""
    cache_key = f"{round(lat, 4)},{round(lon, 4)}"
    if cache_key in _reverse_cache:
        return _reverse_cache[cache_key]

    url = "https://nominatim.openstreetmap.org/reverse"
    params = {
        "lat": lat,
        "lon": lon,
        "format": "json",
        "addressdetails": 1,
        "accept-language": "ru",
    }
    headers = {
        "User-Agent": "TaxiTelegramBotClient/1.0 (contact: info@taxibot.local)"
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=4.0)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    addr = data.get("address", {})
                    road = addr.get("road") or addr.get("pedestrian") or addr.get("street")
                    house_number = addr.get("house_number")
                    city = addr.get("city") or addr.get("town") or addr.get("suburb") or addr.get("village")
                    
                    parts = []
                    if road:
                        parts.append(road)
                    if house_number:
                        parts.append(f"д. {house_number}")
                    if city and not parts:
                        parts.append(city)
                        
                    formatted_address = ", ".join(parts) if parts else data.get("display_name", f"{lat:.5f}, {lon:.5f}")
                    # Keep short
                    if len(formatted_address) > 100:
                        formatted_address = formatted_address.split(",")[0] + ", " + formatted_address.split(",")[1]
                        
                    _reverse_cache[cache_key] = formatted_address
                    return formatted_address
    except Exception as e:
        logger.warning(f"Reverse geocode error for ({lat}, {lon}): {e}")

    fallback = f"Координаты: {lat:.4f}, {lon:.4f}"
    _reverse_cache[cache_key] = fallback
    return fallback


async def forward_geocode(query: str) -> Optional[Dict[str, Any]]:
    """Searches for address coordinates by name using OSM Nominatim."""
    clean_query = query.strip()
    if not clean_query:
        return None
        
    if clean_query in _geocode_cache:
        return _geocode_cache[clean_query]

    url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": clean_query,
        "format": "json",
        "addressdetails": 1,
        "limit": 5,
        "accept-language": "ru",
    }
    headers = {
        "User-Agent": "TaxiTelegramBotClient/1.0 (contact: info@taxibot.local)"
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=4.0)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data and len(data) > 0:
                        item = data[0]
                        res = {
                            "lat": float(item["lat"]),
                            "lon": float(item["lon"]),
                            "display_name": item.get("display_name"),
                            "name": item.get("name") or clean_query,
                        }
                        _geocode_cache[clean_query] = res
                        return res
    except Exception as e:
        logger.warning(f"Forward geocode error for '{query}': {e}")

    return None
