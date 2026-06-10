import re

import geonamescache

from routing.services.constants import STATE_CENTROIDS


_gc = geonamescache.GeonamesCache()
_city_lookup: dict[tuple[str, str], tuple[float, float]] = {}

for city in _gc.get_cities().values():
    if city["countrycode"] != "US":
        continue
    state_code = city.get("admin1code", "")
    if len(state_code) != 2:
        continue
    city_name = city["name"].strip().lower()
    key = (city_name, state_code)
    if key not in _city_lookup:
        _city_lookup[key] = (city["latitude"], city["longitude"])


def _normalize_city(city: str) -> str:
    return re.sub(r"\s+", " ", city.strip()).lower()


def geocode_station(city: str, state: str) -> tuple[float, float]:
    state = state.strip().upper()
    city_key = _normalize_city(city)

    coords = _city_lookup.get((city_key, state))
    if coords:
        return coords

    for (name, st), position in _city_lookup.items():
        if st == state and (city_key in name or name in city_key):
            return position

    if state not in STATE_CENTROIDS:
        raise KeyError(state)
    return STATE_CENTROIDS[state]
