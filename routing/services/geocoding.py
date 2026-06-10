from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import requests

from routing.services.constants import NOMINATIM_BASE_URL, NOMINATIM_USER_AGENT


class GeocodingError(Exception):
    pass


@lru_cache(maxsize=256)
def geocode_us_location(location: str) -> tuple[float, float]:
    query = location.strip()
    if not query:
        raise GeocodingError("Location cannot be empty.")

    if not query.lower().endswith("usa") and not query.lower().endswith("united states"):
        query = f"{query}, USA"

    response = requests.get(
        f"{NOMINATIM_BASE_URL}/search",
        params={
            "q": query,
            "format": "json",
            "limit": 1,
            "countrycodes": "us",
        },
        headers={"User-Agent": NOMINATIM_USER_AGENT},
        timeout=15,
    )
    response.raise_for_status()
    results = response.json()
    if not results:
        raise GeocodingError(f"Could not geocode location: {location}")

    return float(results[0]["lat"]), float(results[0]["lon"])


def geocode_trip_endpoints(
    start_location: str,
    end_location: str,
) -> tuple[tuple[float, float], tuple[float, float]]:
    with ThreadPoolExecutor(max_workers=2) as executor:
        start_future = executor.submit(geocode_us_location, start_location)
        end_future = executor.submit(geocode_us_location, end_location)
        return start_future.result(), end_future.result()
