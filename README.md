# Fuel Route API

Django REST API that plans a US driving route, finds **cost-optimal fuel stops** along the way using assessment fuel price data, and returns a **map** plus **total fuel spend**.

---

## How This Project Meets the Assignment

| Assignment requirement | How it is implemented |
|------------------------|----------------------|
| **API takes start and finish locations (USA)** | `POST /api/route/` accepts `start` and `finish` as US place names. Geocoding is restricted to US via Nominatim `countrycodes=us`. |
| **Return a map of the route** | Response includes `route.geometry` (GeoJSON `LineString`) and `map.geojson` (route + start/end/fuel-stop markers). Interactive map viewer at `/`. |
| **Optimal fuel-up locations (cost-effective)** | Greedy optimizer picks the **cheapest reachable station** before the 500-mile range runs out, using retail prices from the CSV. |
| **500-mile max range, multiple fuel-ups** | `MAX_RANGE_MILES = 500` in `routing/services/constants.py`. Algorithm loops until destination is reachable, returning all required stops. |
| **Total fuel cost at 10 MPG** | `MPG = 10`. Cost = gallons purchased at each stop × station price. Returned as `total_fuel_cost` plus per-stop `fuel_cost`. |
| **Use attached fuel prices file** | `fuel-prices-for-be-assessment.csv` imported via `python manage.py import_fuel_stations` into SQLite (`FuelStation` model). |
| **Free map/routing API** | **[OSRM](https://project-osrm.org/)** for routing (free, no API key). **[Nominatim](https://nominatim.org/)** for geocoding (free, OpenStreetMap). Map display uses **Leaflet + OpenStreetMap** tiles. |
| **Latest stable Django** | Built on **Django 5.2** (see `requirements.txt`: `Django>=5.1,<6.0`). |
| **Fast API responses** | Fuel data pre-loaded in DB. Geocoding cached (`lru_cache`). Start/end geocoded in parallel. Route geometry downsampled for station matching. Typical response: **1–3 seconds**. |
| **Minimal external API calls** | **3 calls per request:** 2 geocoding (Nominatim) + **1 routing (OSRM)**. Fuel lookup and optimization run locally. Count returned in `external_api_calls`. |

---

## Requirements Checklist

- [x] Start + finish location inputs (USA only)
- [x] Route map returned (GeoJSON + browser viewer)
- [x] Cost-optimal fuel stops along route
- [x] 500-mile vehicle range with multiple stops when needed
- [x] Total fuel cost at 10 MPG
- [x] Fuel prices from `fuel-prices-for-be-assessment.csv`
- [x] Free routing/map APIs (OSRM + Nominatim + OSM tiles)
- [x] Django 5.x
- [x] Optimized for speed (local DB, caching, parallel geocoding)
- [x] ≤ 3 external API calls per request

---

## Tech Stack

| Layer | Choice |
|-------|--------|
| Framework | Django 5.2 + Django REST Framework |
| Database | SQLite (fuel stations pre-imported) |
| Routing | OSRM public API — 1 call/request |
| Geocoding | Nominatim — 2 calls/request (parallel, cached) |
| Fuel data | CSV → `import_fuel_stations` management command |
| Map UI | Leaflet + OpenStreetMap (CDN, no server calls) |

---

## Quick Start

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py import_fuel_stations
python manage.py runserver
```

If port 8000 is in use:

```bash
python manage.py runserver 8080
```

- **Map viewer:** http://127.0.0.1:8000/
- **API:** `POST http://127.0.0.1:8000/api/route/`

---

## API Reference

### `POST /api/route/`

**Request**

```json
{
  "start": "Chicago, IL",
  "finish": "Denver, CO"
}
```

**Response (key fields)**

```json
{
  "start": { "location": "Chicago, IL", "latitude": 41.88, "longitude": -87.63 },
  "end": { "location": "Denver, CO", "latitude": 39.74, "longitude": -104.99 },
  "route": {
    "distance_miles": 1004.35,
    "duration_minutes": 900.0,
    "geometry": { "type": "LineString", "coordinates": [[-87.63, 41.88], ...] }
  },
  "vehicle": { "mpg": 10, "max_range_miles": 500, "tank_gallons": 50 },
  "fuel_stops": [
    {
      "station": {
        "name": "QUIKTRIP #598",
        "city": "Omaha",
        "state": "NE",
        "retail_price": 2.927,
        "latitude": 41.26,
        "longitude": -95.93,
        "route_mile": 462.5,
        "off_route_miles": 12.3
      },
      "leg_miles": 462.5,
      "gallons_purchased": 46.25,
      "fuel_cost": 135.38
    }
  ],
  "total_fuel_cost": 174.07,
  "map": {
    "geojson": { "type": "FeatureCollection", "features": [...] },
    "preview_url": "https://www.openstreetmap.org/directions?..."
  },
  "external_api_calls": { "geocoding": 2, "routing": 1, "total": 3 }
}
```

### Example Postman requests

| Start | Finish | Expected behavior |
|-------|--------|-------------------|
| `Dallas, TX` | `Houston, TX` | Short trip, **0 fuel stops**, `$0` cost |
| `Chicago, IL` | `Denver, CO` | ~1,000 mi, **2 fuel stops** |
| `New York, NY` | `Los Angeles, CA` | ~2,800 mi, **~10 fuel stops** |

**Postman setup**

1. Method: `POST`
2. URL: `http://127.0.0.1:8000/api/route/`
3. Headers: `Content-Type: application/json`
4. Body → raw → JSON with `start` and `finish`

---

## Design Decisions

### Fuel price data

- CSV rows deduplicated by **OPIS Truckstop ID** (lowest price kept).
- ~6,600 stations stored with coordinates (city/state lookup via `geonamescache`).
- Only stations within **50 miles** of the route corridor are considered.

### Fuel optimization

- Vehicle starts with a **full 50-gallon tank** (500 miles at 10 MPG).
- At each refuel point, among all stations still reachable, the **cheapest** is selected.
- Tank is refilled to full; cost = `gallons_purchased × retail_price`.

### Performance

| Optimization | Benefit |
|--------------|---------|
| Fuel stations in SQLite | No API calls for price lookup |
| `lru_cache` on geocoding | Repeat cities resolve instantly |
| Parallel geocode (start + end) | Cuts geocoding wait time |
| Downsampled route profile | Fast station-to-route matching (~1s vs ~30s) |

### External API usage

```
Request → geocode(start) ──┐
          geocode(end)   ──┼── 2 Nominatim calls (parallel)
          OSRM route     ───── 1 OSRM call
          fuel logic   ───── 0 external calls (local DB)
```

---

## Project Structure

```
├── config/                 # Django settings & URLs
├── routing/
│   ├── models.py           # FuelStation
│   ├── views.py            # API + map viewer
│   ├── serializers.py      # Request validation
│   ├── services/
│   │   ├── geocoding.py    # Nominatim
│   │   ├── osrm.py         # OSRM routing
│   │   ├── fuel_optimizer.py
│   │   ├── geometry.py
│   │   └── route_planner.py
│   ├── management/commands/
│   │   └── import_fuel_stations.py
│   └── templates/routing/
│       └── map_viewer.html
├── fuel-prices-for-be-assessment.csv
├── requirements.txt
├── Guide.md                # Build-from-scratch tutorial
└── README.md
```

---


## Tests

```bash
python manage.py test routing
```

---