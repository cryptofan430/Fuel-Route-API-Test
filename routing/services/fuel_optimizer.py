from dataclasses import dataclass

from routing.services.constants import MPG, MAX_RANGE_MILES, TANK_GALLONS


@dataclass
class RouteFuelStation:
    opis_id: int
    name: str
    address: str
    city: str
    state: str
    retail_price: float
    latitude: float
    longitude: float
    route_mile: float
    off_route_miles: float


@dataclass
class FuelStopPlan:
    station: RouteFuelStation
    gallons_purchased: float
    fuel_cost: float
    leg_miles: float


@dataclass
class FuelPlanResult:
    fuel_stops: list[FuelStopPlan]
    total_fuel_cost: float
    total_distance_miles: float


class FuelPlanningError(Exception):
    pass


def plan_fuel_stops(
    total_distance_miles: float,
    stations: list[RouteFuelStation],
) -> FuelPlanResult:
    if total_distance_miles <= MAX_RANGE_MILES:
        return FuelPlanResult([], 0.0, total_distance_miles)

    sorted_stations = sorted(stations, key=lambda station: station.route_mile)
    current_mile = 0.0
    fuel_gallons = TANK_GALLONS
    total_cost = 0.0
    fuel_stops: list[FuelStopPlan] = []

    while current_mile + fuel_gallons * MPG < total_distance_miles - 1e-6:
        reachable_miles = current_mile + fuel_gallons * MPG
        candidates = [
            station
            for station in sorted_stations
            if current_mile < station.route_mile <= reachable_miles
        ]

        if not candidates:
            raise FuelPlanningError(
                "No fuel stations found within vehicle range along this route."
            )

        chosen = min(candidates, key=lambda station: station.retail_price)
        leg_miles = chosen.route_mile - current_mile
        gallons_used = leg_miles / MPG
        fuel_on_arrival = fuel_gallons - gallons_used
        gallons_purchased = TANK_GALLONS - fuel_on_arrival
        stop_cost = gallons_purchased * chosen.retail_price

        fuel_stops.append(
            FuelStopPlan(
                station=chosen,
                gallons_purchased=round(gallons_purchased, 2),
                fuel_cost=round(stop_cost, 2),
                leg_miles=round(leg_miles, 2),
            )
        )
        total_cost += stop_cost
        current_mile = chosen.route_mile
        fuel_gallons = TANK_GALLONS

    return FuelPlanResult(
        fuel_stops=fuel_stops,
        total_fuel_cost=round(total_cost, 2),
        total_distance_miles=round(total_distance_miles, 2),
    )
