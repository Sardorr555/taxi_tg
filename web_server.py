import logging
from pathlib import Path
from fastapi import FastAPI, Query, HTTPException, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings, BASE_DIR
from bot.database.db import get_session, get_active_tariffs, get_promo_code, init_db
from bot.services.pricing import calculate_haversine_distance, estimate_duration_minutes, calculate_order_price
from bot.services.geocoding import reverse_geocode, forward_geocode

logger = logging.getLogger(__name__)

app = FastAPI(title="Taxi Client Mini App & API", version="1.0.0")

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

WEBAPP_DIR = BASE_DIR / "webapp"

# Static files for CSS & JS
app.mount("/css", StaticFiles(directory=str(WEBAPP_DIR / "css")), name="css")
app.mount("/js", StaticFiles(directory=str(WEBAPP_DIR / "js")), name="js")


# Serve index.html at root
@app.get("/")
async def serve_index():
    return FileResponse(str(WEBAPP_DIR / "index.html"))


@app.get("/health")
async def health_check():
    return {"status": "ok", "app": "Taxi Telegram Client API"}


# --- API Models ---
class CalculateRequest(BaseModel):
    pickup_lat: float
    pickup_lon: float
    dropoff_lat: float
    dropoff_lon: float
    tariff_code: str = "economy"
    options: Optional[List[str]] = []
    promo_code: Optional[str] = None


@app.get("/api/tariffs")
async def api_get_tariffs(session: AsyncSession = Depends(get_session)):
    """Returns list of active tariffs."""
    tariffs = await get_active_tariffs(session)
    return [
        {
            "code": t.code,
            "name": t.name,
            "icon": t.icon,
            "description": t.description,
            "base_price": t.base_price,
            "per_km_price": t.per_km_price,
            "per_minute_price": t.per_minute_price,
            "min_price": t.min_price,
            "multiplier": t.multiplier,
        }
        for t in tariffs
    ]


@app.post("/api/calculate")
async def api_calculate_route(req: CalculateRequest, session: AsyncSession = Depends(get_session)):
    """Calculates route distance, duration and tariffs prices."""
    dist_km = calculate_haversine_distance(req.pickup_lat, req.pickup_lon, req.dropoff_lat, req.dropoff_lon)
    dur_min = estimate_duration_minutes(dist_km)

    tariffs = await get_active_tariffs(session)
    promo = None
    if req.promo_code:
        promo = await get_promo_code(session, req.promo_code)

    calculations = {}
    for t in tariffs:
        calc = calculate_order_price(
            tariff=t,
            distance_km=dist_km,
            duration_min=dur_min,
            selected_options=req.options,
            promo=promo,
        )
        calculations[t.code] = calc

    return {
        "distance_km": dist_km,
        "duration_min": dur_min,
        "prices": calculations,
        "promo_applied": bool(promo),
    }


@app.get("/api/promos/validate")
async def api_validate_promo(code: str = Query(..., min_length=2), session: AsyncSession = Depends(get_session)):
    """Validates promo code and returns discount parameters."""
    promo = await get_promo_code(session, code)
    if not promo:
        raise HTTPException(status_code=404, detail="Промокод не найден")

    return {
        "code": promo.code,
        "discount_percent": promo.discount_percent,
        "discount_fixed": promo.discount_fixed,
        "min_order_amount": promo.min_order_amount,
        "valid": True,
    }


@app.get("/api/geocode/reverse")
async def api_reverse_geocode(lat: float, lon: float):
    """Reverse geocode coordinates into address string."""
    addr = await reverse_geocode(lat, lon)
    return {"address": addr, "lat": lat, "lon": lon}


@app.get("/api/geocode/search")
async def api_forward_geocode(q: str):
    """Forward geocode query into coordinates."""
    res = await forward_geocode(q)
    if not res:
        raise HTTPException(status_code=404, detail="Адрес не найден")
    return res
