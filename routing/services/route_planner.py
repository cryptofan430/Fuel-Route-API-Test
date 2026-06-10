from routing.models import FuelStation
from routing.services.constants import ROUTE_CORRIDOR_MILES
from routing.services.fuel_optimizer import (
    FuelPlanningError,
    RouteFuelStation,
    plan_fuel_stops,
)
from routing.services.geometry import (
    build_route_profile,
    nearest_route_point,
    route_bounding_box,
)
from routing.services.geocoding import GeocodingError, geocode_trip_endpoints
from routing.services.osrm import RoutingError, fetch_route


class RoutePlannerError(Exception):
    pass


def _stations_near_route(coordinates: list[list[float]]) -> list[RouteFuelStation]:
    min_lat, max_lat, min_lon, max_lon = route_bounding_box(coordinates)
    queryset = FuelStation.objects.filter(
        latitude__gte=min_lat,
        latitude__lte=max_lat,
        longitude__gte=min_lon,
        longitude__lte=max_lon,
    )

    profile = build_route_profile(coordinates)
    nearby: list[RouteFuelStation] = []

    for station in queryset.only(
        "opis_id",
        "name",
        "address",
        "city",
        "state",
        "retail_price",
        "latitude",
        "longitude",
    ).iterator(chunk_size=1000):
        route_mile, off_route_miles = nearest_route_point(
            station.latitude,
            station.longitude,
            profile,
        )
        if off_route_miles > ROUTE_CORRIDOR_MILES:
            continue
        nearby.append(
            RouteFuelStation(
                opis_id=station.opis_id,
                name=station.name,
                address=station.address,
                city=station.city,
                state=station.state,
                retail_price=station.retail_price,
                latitude=station.latitude,
                longitude=station.longitude,
                route_mile=route_mile,
                off_route_miles=off_route_miles,
            )
        )

    deduped: dict[int, RouteFuelStation] = {}
    for station in nearby:
        existing = deduped.get(station.opis_id)
        if existing is None or station.retail_price < existing.retail_price:
            deduped[station.opis_id] = station
    return list(deduped.values())


def _build_map_geojson(
    route_geometry: dict,
    fuel_stops: list,
    start: dict,
    end: dict,
) -> dict:
    features = [
        {
            "type": "Feature",
            "properties": {"type": "route"},
            "geometry": route_geometry,
        },
        {
            "type": "Feature",
            "properties": {"type": "start", "label": start["location"]},
            "geometry": {
                "type": "Point",
                "coordinates": [start["longitude"], start["latitude"]],
            },
        },
        {
            "type": "Feature",
            "properties": {"type": "end", "label": end["location"]},
            "geometry": {
                "type": "Point",
                "coordinates": [end["longitude"], end["latitude"]],
            },
        },
    ]

    for index, stop in enumerate(fuel_stops, start=1):
        station = stop["station"]
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "type": "fuel_stop",
                    "stop_number": index,
                    "name": station["name"],
                    "retail_price": station["retail_price"],
                    "fuel_cost": stop["fuel_cost"],
                    "gallons_purchased": stop["gallons_purchased"],
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [station["longitude"], station["latitude"]],
                },
            }
        )

    return {"type": "FeatureCollection", "features": features}


def _build_map_preview_url(
    start_lat: float,
    start_lon: float,
    end_lat: float,
    end_lon: float,
) -> str:
    return (
        "https://www.openstreetmap.org/directions"
        f"?engine=fossgis_osrm_car&route={start_lat}%2C{start_lon}%2C{end_lat}%2C{end_lon}"
    )


def plan_route(start_location: str, end_location: str) -> dict:
    try:
        (start_lat, start_lon), (end_lat, end_lon) = geocode_trip_endpoints(
            start_location,
            end_location,
        )
        route = fetch_route(start_lat, start_lon, end_lat, end_lon)
        nearby_stations = _stations_near_route(route["geometry"]["coordinates"])
        fuel_plan = plan_fuel_stops(route["distance_miles"], nearby_stations)
    except GeocodingError as exc:
        raise RoutePlannerError(str(exc)) from exc
    except RoutingError as exc:
        raise RoutePlannerError(str(exc)) from exc
    except FuelPlanningError as exc:
        raise RoutePlannerError(str(exc)) from exc

    fuel_stops = [
        {
            "station": {
                "opis_id": stop.station.opis_id,
                "name": stop.station.name,
                "address": stop.station.address,
                "city": stop.station.city,
                "state": stop.station.state,
                "retail_price": round(stop.station.retail_price, 3),
                "latitude": stop.station.latitude,
                "longitude": stop.station.longitude,
                "route_mile": round(stop.station.route_mile, 2),
                "off_route_miles": round(stop.station.off_route_miles, 2),
            },
            "leg_miles": stop.leg_miles,
            "gallons_purchased": stop.gallons_purchased,
            "fuel_cost": stop.fuel_cost,
        }
        for stop in fuel_plan.fuel_stops
    ]

    start = {
        "location": start_location,
        "latitude": start_lat,
        "longitude": start_lon,
    }
    end = {
        "location": end_location,
        "latitude": end_lat,
        "longitude": end_lon,
    }

    return {
        "start": start,
        "end": end,
        "route": {
            "distance_miles": round(route["distance_miles"], 2),
            "duration_minutes": round(route["duration_seconds"] / 60, 1),
            "geometry": route["geometry"],
        },
        "vehicle": {
            "mpg": 10,
            "max_range_miles": 500,
            "tank_gallons": 50,
        },
        "fuel_stops": fuel_stops,
        "total_fuel_cost": fuel_plan.total_fuel_cost,
        "map": {
            "geojson": _build_map_geojson(route["geometry"], fuel_stops, start, end),
            "preview_url": _build_map_preview_url(
                start_lat, start_lon, end_lat, end_lon
            ),
        },
        "external_api_calls": {
            "geocoding": 2,
            "routing": 1,
            "total": 3,
        },
    }
