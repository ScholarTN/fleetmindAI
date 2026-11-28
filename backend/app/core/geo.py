"""
Geography helpers: a gazetteer of the freight hubs FleetMind serves plus
great-circle maths. Kept offline on purpose so routing works without any
third-party mapping API.
"""
import math

CITY_COORDS: dict[str, tuple[float, float]] = {
    "Albuquerque, NM": (35.0844, -106.6504),
    "Atlanta, GA": (33.7490, -84.3880),
    "Austin, TX": (30.2672, -97.7431),
    "Baltimore, MD": (39.2904, -76.6122),
    "Birmingham, AL": (33.5186, -86.8104),
    "Boise, ID": (43.6150, -116.2023),
    "Boston, MA": (42.3601, -71.0589),
    "Charlotte, NC": (35.2271, -80.8431),
    "Chicago, IL": (41.8781, -87.6298),
    "Cincinnati, OH": (39.1031, -84.5120),
    "Cleveland, OH": (41.4993, -81.6944),
    "Columbus, OH": (39.9612, -82.9988),
    "Dallas, TX": (32.7767, -96.7970),
    "Denver, CO": (39.7392, -104.9903),
    "Des Moines, IA": (41.5868, -93.6250),
    "Detroit, MI": (42.3314, -83.0458),
    "El Paso, TX": (31.7619, -106.4850),
    "Fresno, CA": (36.7378, -119.7871),
    "Houston, TX": (29.7604, -95.3698),
    "Indianapolis, IN": (39.7684, -86.1581),
    "Jacksonville, FL": (30.3322, -81.6557),
    "Kansas City, MO": (39.0997, -94.5786),
    "Laredo, TX": (27.5306, -99.4803),
    "Las Vegas, NV": (36.1699, -115.1398),
    "Los Angeles, CA": (34.0522, -118.2437),
    "Louisville, KY": (38.2527, -85.7585),
    "Memphis, TN": (35.1495, -90.0490),
    "Miami, FL": (25.7617, -80.1918),
    "Milwaukee, WI": (43.0389, -87.9065),
    "Minneapolis, MN": (44.9778, -93.2650),
    "Nashville, TN": (36.1627, -86.7816),
    "New Orleans, LA": (29.9511, -90.0715),
    "Newark, NJ": (40.7357, -74.1724),
    "Oklahoma City, OK": (35.4676, -97.5164),
    "Omaha, NE": (41.2565, -95.9345),
    "Philadelphia, PA": (39.9526, -75.1652),
    "Phoenix, AZ": (33.4484, -112.0740),
    "Pittsburgh, PA": (40.4406, -79.9959),
    "Portland, OR": (45.5152, -122.6784),
    "Reno, NV": (39.5296, -119.8138),
    "Richmond, VA": (37.5407, -77.4360),
    "Sacramento, CA": (38.5816, -121.4944),
    "Salt Lake City, UT": (40.7608, -111.8910),
    "San Antonio, TX": (29.4241, -98.4936),
    "Savannah, GA": (32.0809, -81.0912),
    "Seattle, WA": (47.6062, -122.3321),
    "Spokane, WA": (47.6588, -117.4260),
    "St. Louis, MO": (38.6270, -90.1994),
    "Tampa, FL": (27.9506, -82.4572),
    "Tulsa, OK": (36.1540, -95.9928),
}

# Road distance is longer than the great-circle distance; 1.18 is a common
# rule-of-thumb circuity factor for US interstate freight.
ROAD_CIRCUITY = 1.18
EARTH_RADIUS_MILES = 3958.8


def city_key(city: str, state: str) -> str:
    return f"{city.strip()}, {state.strip().upper()}"


def lookup(location: str | None) -> tuple[float, float] | None:
    if not location:
        return None
    if location in CITY_COORDS:
        return CITY_COORDS[location]
    low = location.lower()
    for name, coords in CITY_COORDS.items():
        if name.lower() == low or name.split(",")[0].lower() == low.split(",")[0].strip():
            return coords
    return None


def lookup_city(city: str, state: str) -> tuple[float, float] | None:
    return lookup(city_key(city, state))


def haversine_miles(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(h))


def road_miles(a: tuple[float, float], b: tuple[float, float]) -> float:
    return haversine_miles(a, b) * ROAD_CIRCUITY


def interpolate(a: tuple[float, float], b: tuple[float, float], fraction: float) -> tuple[float, float]:
    """Point at `fraction` (0..1) along the great circle from a to b."""
    fraction = max(0.0, min(1.0, fraction))
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    d = 2 * math.asin(
        math.sqrt(
            math.sin((lat2 - lat1) / 2) ** 2
            + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
        )
    )
    if d == 0:
        return a
    A = math.sin((1 - fraction) * d) / math.sin(d)
    B = math.sin(fraction * d) / math.sin(d)
    x = A * math.cos(lat1) * math.cos(lon1) + B * math.cos(lat2) * math.cos(lon2)
    y = A * math.cos(lat1) * math.sin(lon1) + B * math.cos(lat2) * math.sin(lon2)
    z = A * math.sin(lat1) + B * math.sin(lat2)
    lat = math.atan2(z, math.sqrt(x * x + y * y))
    lon = math.atan2(y, x)
    return (round(math.degrees(lat), 5), round(math.degrees(lon), 5))


def nearest_city(point: tuple[float, float]) -> str:
    return min(CITY_COORDS, key=lambda name: haversine_miles(point, CITY_COORDS[name]))
