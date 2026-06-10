import math
from dataclasses import dataclass

EARTH_RADIUS_MILES = 3958.8


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    lat1_r, lon1_r = math.radians(lat1), math.radians(lon1)
    lat2_r, lon2_r = math.radians(lat2), math.radians(lon2)
    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(min(1.0, math.sqrt(a)))


@dataclass
class RoutePoint:
    latitude: float
    longitude: float
    distance_miles: float


def build_route_profile(
    coordinates: list[list[float]],
    max_points: int = 400,
) -> list[RoutePoint]:
    if not coordinates:
        return []

    if len(coordinates) > max_points:
        step = max(1, len(coordinates) // max_points)
        sampled = coordinates[::step]
        if sampled[-1] != coordinates[-1]:
            sampled.append(coordinates[-1])
        coordinates = sampled

    profile = [RoutePoint(coordinates[0][1], coordinates[0][0], 0.0)]
    cumulative = 0.0
    for index in range(1, len(coordinates)):
        lon, lat = coordinates[index]
        prev = coordinates[index - 1]
        cumulative += haversine_miles(prev[1], prev[0], lat, lon)
        profile.append(RoutePoint(lat, lon, cumulative))
    return profile


def nearest_route_point(
    latitude: float,
    longitude: float,
    profile: list[RoutePoint],
) -> tuple[float, float]:
    best_distance = float("inf")
    best_route_mile = 0.0

    for point in profile:
        distance = haversine_miles(latitude, longitude, point.latitude, point.longitude)
        if distance < best_distance:
            best_distance = distance
            best_route_mile = point.distance_miles

    return best_route_mile, best_distance


def _project_point_on_segment(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> tuple[float, float, float]:
    abx = bx - ax
    aby = by - ay
    apx = px - ax
    apy = py - ay
    ab_len_sq = abx * abx + aby * aby
    if ab_len_sq == 0:
        return ax, ay, math.hypot(apx, apy)
    t = max(0.0, min(1.0, (apx * abx + apy * aby) / ab_len_sq))
    closest_x = ax + t * abx
    closest_y = ay + t * aby
    distance_deg = math.hypot(px - closest_x, py - closest_y)
    return closest_x, closest_y, distance_deg


def project_onto_route(
    latitude: float,
    longitude: float,
    profile: list[RoutePoint],
) -> tuple[float, float]:
    if not profile:
        return 0.0, float("inf")

    best_distance = float("inf")
    best_route_mile = 0.0

    for index in range(len(profile) - 1):
        start = profile[index]
        end = profile[index + 1]
        _, _, distance_deg = _project_point_on_segment(
            longitude,
            latitude,
            start.longitude,
            start.latitude,
            end.longitude,
            end.latitude,
        )
        segment_length = haversine_miles(
            start.latitude,
            start.longitude,
            end.latitude,
            end.longitude,
        )
        if segment_length == 0:
            route_distance = start.distance_miles
            off_route = haversine_miles(
                latitude, longitude, start.latitude, start.longitude
            )
        else:
            closest_lon, closest_lat, _ = _project_point_on_segment(
                longitude,
                latitude,
                start.longitude,
                start.latitude,
                end.longitude,
                end.latitude,
            )
            along = haversine_miles(
                start.latitude, start.longitude, closest_lat, closest_lon
            )
            route_distance = start.distance_miles + along
            off_route = haversine_miles(latitude, longitude, closest_lat, closest_lon)

        if off_route < best_distance:
            best_distance = off_route
            best_route_mile = route_distance

    return best_route_mile, best_distance


def route_bounding_box(
    coordinates: list[list[float]], padding_degrees: float = 1.0
) -> tuple[float, float, float, float]:
    lats = [coord[1] for coord in coordinates]
    lons = [coord[0] for coord in coordinates]
    return (
        min(lats) - padding_degrees,
        max(lats) + padding_degrees,
        min(lons) - padding_degrees,
        max(lons) + padding_degrees,
    )
