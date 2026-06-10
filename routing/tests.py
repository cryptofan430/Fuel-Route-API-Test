import json
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase

from routing.models import FuelStation
from routing.services.fuel_optimizer import RouteFuelStation, plan_fuel_stops


class FuelOptimizerTests(SimpleTestCase):
    def test_no_stops_when_trip_within_range(self):
        result = plan_fuel_stops(400, [])
        self.assertEqual(result.fuel_stops, [])
        self.assertEqual(result.total_fuel_cost, 0.0)

    def test_picks_cheapest_reachable_station(self):
        stations = [
            RouteFuelStation(1, "Expensive", "", "A", "NE", 4.0, 41.0, -96.0, 200, 1),
            RouteFuelStation(2, "Cheap", "", "B", "NE", 2.5, 41.1, -96.1, 250, 1),
            RouteFuelStation(3, "Later Cheap", "", "C", "CO", 2.0, 39.0, -104.0, 600, 1),
        ]
        result = plan_fuel_stops(800, stations)
        self.assertEqual(len(result.fuel_stops), 2)
        self.assertEqual(result.fuel_stops[0].station.opis_id, 2)
        self.assertEqual(result.fuel_stops[1].station.opis_id, 3)


class MapViewerTests(TestCase):
    def test_map_viewer_page_loads(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fuel Route Planner")
        self.assertContains(response, "leaflet")


class RouteApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        FuelStation.objects.bulk_create(
            [
                FuelStation(
                    opis_id=999,
                    name="TEST STATION OMAHA",
                    address="I-80",
                    city="Omaha",
                    state="NE",
                    retail_price=2.90,
                    latitude=41.2565,
                    longitude=-95.9345,
                ),
                FuelStation(
                    opis_id=1000,
                    name="TEST STATION DENVER",
                    address="I-70",
                    city="Denver",
                    state="CO",
                    retail_price=3.10,
                    latitude=39.7392,
                    longitude=-104.9903,
                ),
            ]
        )

    @patch("routing.services.route_planner.fetch_route")
    @patch("routing.services.route_planner.geocode_trip_endpoints")
    def test_route_endpoint_returns_map_and_fuel_data(
        self,
        mock_geocode,
        mock_fetch_route,
    ):
        mock_geocode.return_value = ((41.8781, -87.6298), (39.7392, -104.9903))
        mock_fetch_route.return_value = {
            "geometry": {
                "type": "LineString",
                "coordinates": [
                    [-87.6298, 41.8781],
                    [-95.9345, 41.2565],
                    [-104.9903, 39.7392],
                ],
            },
            "distance_miles": 480.0,
            "duration_seconds": 54000,
        }

        response = self.client.post(
            "/api/route/",
            data=json.dumps(
                {"start": "Chicago, IL", "finish": "Denver, CO"},
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertIn("map", payload)
        self.assertEqual(payload["map"]["geojson"]["type"], "FeatureCollection")
        self.assertIn("total_fuel_cost", payload)
        self.assertEqual(payload["vehicle"]["max_range_miles"], 500)
