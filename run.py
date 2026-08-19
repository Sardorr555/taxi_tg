import sys
import uvicorn
from app.config import settings

# Ensure UTF-8 output encoding on Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def main():
    print("=" * 60)
    print(" [TAXI] Telegram Taxi Service Backend & Bot")
    print(f" [HTTP] Host: http://{settings.SERVER_HOST}:{settings.SERVER_PORT}")
    print(f" [CITY] Default City: {settings.DEFAULT_CITY} ({settings.DEFAULT_LAT}, {settings.DEFAULT_LON})")
    print(f" [SEARCH] Radius: {settings.DRIVER_SEARCH_RADIUS_KM} km | GPS Timeout: {settings.DRIVER_LOCATION_TIMEOUT} s")
    print("=" * 60)

    uvicorn.run(
        "app.main:app",
        host=settings.SERVER_HOST,
        port=settings.SERVER_PORT,
        reload=settings.DEBUG,
        log_level="info" if not settings.DEBUG else "debug"
    )


if __name__ == "__main__":
    main()
