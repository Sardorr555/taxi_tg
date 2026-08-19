from typing import Optional, Tuple
from geoalchemy2.elements import WKTElement
from geoalchemy2.shape import to_shape
from shapely.geometry import Point


def validate_coordinates(latitude: float, longitude: float) -> bool:
    """
    Validate geographic coordinates.
    latitude: -90.0 to 90.0
    longitude: -180.0 to 180.0
    """
    if latitude is None or longitude is None:
        return False
    return -90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0


def make_geography_point(longitude: float, latitude: float) -> WKTElement:
    """
    Creates a GeoAlchemy2 WKTElement for PostGIS GEOGRAPHY(POINT, 4326).
    NOTE: PostGIS orders points as (longitude latitude) / (X Y).
    """
    return WKTElement(f"POINT({longitude:.7f} {latitude:.7f})", srid=4326)


def extract_coordinates(geom: Optional[object]) -> Optional[Tuple[float, float]]:
    """
    Extracts (latitude, longitude) tuple from a GeoAlchemy2 / WKBElement / Shapely Point.
    Returns (lat, lon) or None.
    """
    if geom is None:
        return None
    try:
        shape = to_shape(geom)
        if isinstance(shape, Point):
            return float(shape.y), float(shape.x)  # lat, lon
    except Exception:
        pass
    return None
