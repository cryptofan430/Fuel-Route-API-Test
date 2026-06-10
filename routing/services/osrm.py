import requests

from routing.services.constants import OSRM_BASE_URL


class RoutingError(Exception):
    pass


def fetch_route(
    start_lat: float,
    start_lon: float,
    end_lat: float,
    end_lon: float,
) -> dict:
    coordinates = f"{start_lon},{start_lat};{end_lon},{end_lat}"
    response = requests.get(
        f"{OSRM_BASE_URL}/route/v1/driving/{coordinates}",
        params={
            "overview": "full",
            "geometries": "geojson",
            "steps": "false",
        },
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("code") != "Ok" or not payload.get("routes"):
        message = payload.get("message", "Unable to compute route.")
        raise RoutingError(message)

    route = payload["routes"][0]
    return {
        "geometry": route["geometry"],
        "distance_miles": route["distance"] / 1609.344,
        "duration_seconds": route["duration"],
    }