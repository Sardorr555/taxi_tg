import aiohttp
import asyncio
import logging
from typing import Optional, Tuple, Dict, Any
from app.config import settings

logger = logging.getLogger(__name__)

# In-memory caches for geocoding
_reverse_cache: Dict[str, Tuple[str, str]] = {}
_geocode_cache: Dict[str, Any] = {}


class GeocodingService:
    @staticmethod
    async def reverse_geocode(
        latitude: float,
        longitude: float,
        lang: str = "ru"
    ) -> Tuple[str, str]:
        """
        Converts latitude and longitude into (formatted_address, city) using OSM Nominatim.
        Adapts dynamically to the exact location of the user anywhere in the world.
        """
        cache_key = f"{round(latitude, 4)},{round(longitude, 4)},{lang}"
        if cache_key in _reverse_cache:
            return _reverse_cache[cache_key]

        url = "https://nominatim.openstreetmap.org/reverse"
        params = {
            "lat": latitude,
            "lon": longitude,
            "format": "json",
            "addressdetails": 1,
            "accept-language": lang,
        }
        headers = {
            "User-Agent": "TelegramTaxiService/1.0 (contact: info@taxibot.local)"
        }

        try:
            timeout = aiohttp.ClientTimeout(total=4.0)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, params=params, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        addr = data.get("address", {})
                        
                        # Determine city / municipality
                        city = (
                            addr.get("city")
                            or addr.get("town")
                            or addr.get("suburb")
                            or addr.get("village")
                            or addr.get("municipality")
                            or addr.get("state")
                            or settings.DEFAULT_CITY
                        )

                        # Determine street / place details
                        road = addr.get("road") or addr.get("pedestrian") or addr.get("street") or addr.get("amenity")
                        house_number = addr.get("house_number")
                        neighbourhood = addr.get("neighbourhood") or addr.get("suburb") or addr.get("district")

                        parts = []
                        if road:
                            parts.append(road)
                        if house_number:
                            parts.append(f"д. {house_number}" if lang == "ru" else f"{house_number}-уй")
                        elif neighbourhood and not road:
                            parts.append(neighbourhood)

                        if city and not parts:
                            parts.append(city)

                        formatted_address = ", ".join(parts) if parts else data.get("display_name", f"{latitude:.5f}, {longitude:.5f}")
                        
                        # Shorten if overly long
                        if len(formatted_address) > 90 and "," in formatted_address:
                            split_parts = formatted_address.split(",")
                            formatted_address = f"{split_parts[0].strip()}, {split_parts[1].strip()}"

                        result = (formatted_address, city)
                        _reverse_cache[cache_key] = result
                        return result
        except Exception as e:
            logger.warning(f"Reverse geocode lookup warning for ({latitude}, {longitude}): {e}")

        # Fallback
        fallback_address = f"{latitude:.5f}, {longitude:.5f}"
        fallback_city = settings.DEFAULT_CITY
        result = (fallback_address, fallback_city)
        _reverse_cache[cache_key] = result
        return result

    @staticmethod
    async def forward_geocode(query: str, lang: str = "ru") -> Optional[Dict[str, Any]]:
        """Searches coordinates by address query using OSM Nominatim."""
        clean_query = query.strip()
        if not clean_query:
            return None

        cache_key = f"{clean_query.lower()},{lang}"
        if cache_key in _geocode_cache:
            return _geocode_cache[cache_key]

        url = "https://nominatim.openstreetmap.org/search"
        params = {
            "q": clean_query,
            "format": "json",
            "addressdetails": 1,
            "limit": 3,
            "accept-language": lang,
        }
        headers = {
            "User-Agent": "TelegramTaxiService/1.0 (contact: info@taxibot.local)"
        }

        try:
            timeout = aiohttp.ClientTimeout(total=4.0)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url, params=params, headers=headers) as resp:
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
                            _geocode_cache[cache_key] = res
                            return res
        except Exception as e:
            logger.warning(f"Forward geocode error for '{query}': {e}")

        return None
