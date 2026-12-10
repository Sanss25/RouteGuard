# RouteGuard — Weather-Aware Truck Routing

**Plan routes with weather context. Compare alternatives. Understand route risk before departure.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-black?logo=vercel)](https://route-guard-nu.vercel.app/)
[![Backend](https://img.shields.io/badge/Backend-Render-46E3B7?logo=render)](https://routeguard-jd2d.onrender.com/api/health)
[![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-646CFF?logo=vite)](https://route-guard-nu.vercel.app/)

RouteGuard is a weather-aware route-planning prototype. It retrieves alternative driving routes, estimates weather conditions at checkpoint arrival times, scores weather risk using defined thresholds and load-related rules, and recommends an eligible route. An interactive map displays route risk and a 49-hour forecast heatmap.

> **Routing limitation:** RouteGuard currently uses Mapbox's standard `driving` profile. This is automotive routing, not truck-restricted or HGV routing. It does not validate vehicle dimensions, weight restrictions, bridge clearances, hazmat rules, or truck-specific road access. Treat it as a weather-risk planning prototype, not truck-compliant navigation.

## Live application

**[Open RouteGuard](https://route-guard-nu.vercel.app/)**

### Live dashboard

![RouteGuard live dashboard showing route alternatives, recommendation, risk summaries, and weather heatmap](docs/screenshots/routeguard-live-dashboard.png)

### Forecast exploration — +12 hours

![RouteGuard map with the weather heatmap forecast slider set to plus 12 hours](docs/screenshots/routeguard-forecast-plus-12h.png)

## Features

- **Alternative route planning:** Retrieves up to three route alternatives from Mapbox Directions when available.
- **Location autocomplete:** Searches origin and destination locations with Mapbox Geocoding.
- **ETA-based weather sampling:** Estimates checkpoint arrival times and matches them to hourly weather forecasts.
- **Weather risk scoring:** Evaluates wind, rain, and snow against the project's risk rules, with load-related inputs.
- **Route comparison:** Summarizes route distance, duration, worst risk, and average risk.
- **Route recommendation:** Ranks eligible routes using risk and travel-time criteria. Routes with unknown weather coverage are not eligible for recommendation.
- **Interactive map:** Displays route alternatives, checkpoint markers, and a weather-risk heatmap.
- **49-hour forecast slider:** Explores forecast offsets from 0 to 48 hours.
- **Route-corridor heatmap:** Samples points approximately every 5 miles along the route geometry; each sample carries forecast risk values for 49 hours.
- **Weather caching:** Batches weather requests and caches data using a rounded 0.1-degree coordinate grid.

## Screenshots

| Live route plan | Forecast at +12h |
|---|---|
| ![Live route plan](docs/screenshots/routeguard-live-dashboard.png) | ![Forecast at plus 12 hours](docs/screenshots/routeguard-forecast-plus-12h.png) |

## Tech stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Data fetching | TanStack Query |
| Mapping | MapLibre GL |
| Backend | Python, Django |
| Routing and geocoding | Mapbox Directions and Geocoding APIs |
| Weather data | Open-Meteo |
| Tests | pytest, pytest-django |
| Deployment | Vercel (frontend), Render (backend) |

## Architecture

```text
Browser
  |
  v
React + TypeScript + Vite (Vercel)
  |  VITE_API_URL
  v
Django API + Gunicorn (Render)
  |
  +--> Mapbox Geocoding
  |
  +--> Mapbox Directions
  |
  +--> Planner orchestration
         |
         +--> Route geometry and checkpoint ETA
         +--> Open-Meteo weather service (batched + cached)
         +--> Pure Python risk scoring
         +--> Route recommendation
```

### Backend modules

- `backend/api/risk.py` — Pure Python weather-risk rules, separated from Django request handling.
- `backend/api/geometry.py` — Route geometry, checkpoint generation, ETA calculations, and mileage attribution.
- `backend/api/recommendation.py` — Route eligibility and ranking logic.
- `backend/api/services/routing.py` — Mapbox route retrieval.
- `backend/api/services/weather.py` — Open-Meteo requests, batching, and caching.
- `backend/api/services/planner.py` — Orchestrates route alternatives, weather samples, checkpoint risk, and heatmap data.
- `backend/api/views.py` — HTTP API endpoints.

### Frontend

`frontend/src` contains the React and TypeScript application, including location autocomplete, route comparison, the MapLibre map, and the forecast heatmap. The heatmap data includes 49 forecast values per sampled point, allowing the slider to change the displayed forecast without requesting the entire route plan again.

## Risk model

Risk levels used by the application:

| Score | Level |
|---:|---|
| 0 | Low |
| 1 | Moderate |
| 2 | High |
| 3 | Severe |
| 4 | No Travel |
| `null` | Unknown |

Risk is evaluated using the project's weather thresholds and load-related rules. Route average risk is a mile-weighted mean. Each checkpoint owns the road segment from the previous checkpoint to itself, and risk mileage is attributed to the ending checkpoint. No-Travel mileage is treated as more severe than Severe mileage during recommendation ranking.

Routes with incomplete weather coverage remain visible for comparison, but are excluded from recommendation eligibility rather than treating missing weather as zero risk.

## API

### `GET /api/geocode?q=...`

Returns matching place labels and coordinates.

Example:

```bash
curl "https://routeguard-jd2d.onrender.com/api/geocode?q=New%20York"
```

### `POST /api/plan`

Plans a route between two coordinate pairs.

Example request:

```json
{
  "origin": { "lat": 40.7128, "lon": -74.0060 },
  "destination": { "lat": 39.9526, "lon": -75.1652 },
  "departure": "2026-12-12T08:00:00Z",
  "load_lb": 35000,
  "interval_miles": 25
}
```

Supported checkpoint intervals: `10`, `25`, and `50` miles.

## Run locally

### Prerequisites

- Python 3.12 or a compatible supported Python version
- Node.js and npm
- A Mapbox access token

### 1. Backend

From the repository root:

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment, then install dependencies:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

Set environment variables. Create `backend/.env` only if your local setup loads it; otherwise set them in your terminal:

```text
MAPBOX_TOKEN=your_mapbox_token
DJANGO_SECRET_KEY=your_local_development_secret
DJANGO_DEBUG=1
CORS_ORIGINS=http://localhost:5173
```

For Windows PowerShell, for example:

```powershell
$env:MAPBOX_TOKEN = "your_mapbox_token"
$env:DJANGO_SECRET_KEY = "your_local_development_secret"
$env:DJANGO_DEBUG = "1"
$env:CORS_ORIGINS = "http://localhost:5173"
```

Run the tests and start Django:

```bash
python -m pytest -v
python manage.py runserver
```

Backend default: `http://127.0.0.1:8000`

### 2. Frontend

Open a second terminal from the repository root:

```bash
cd frontend
npm install
```

Create `frontend/.env` with:

```text
VITE_API_URL=http://localhost:8000
```

Start the development server:

```bash
npm run dev
```

Frontend default: `http://localhost:5173`

## Deployment

| Component | Platform | URL |
|---|---|---|
| Frontend | Vercel | https://route-guard-nu.vercel.app/ |
| Backend health check | Render | https://routeguard-jd2d.onrender.com/api/health |

### Render environment variables

Configure these in the Render service dashboard; do not commit secrets:

- `MAPBOX_TOKEN` — Mapbox access token.
- `DJANGO_SECRET_KEY` — unique production secret.
- `DJANGO_DEBUG=0` — disable Django debug mode.
- `ALLOWED_HOSTS` — set to the Render hostname (for example, `routeguard-jd2d.onrender.com`).
- `CORS_ORIGINS` — set to the deployed frontend origin (for example, `https://route-guard-nu.vercel.app`).

### Vercel environment variable

- `VITE_API_URL=https://routeguard-jd2d.onrender.com`

## Tests

The backend test suite covers risk rules, geometry, and recommendation behavior. Run it from `backend/`:

```bash
python -m pytest -v
```

The development run completed with **44 passing tests**.

## Assumptions and trade-offs

- Checkpoint ETA is estimated as departure plus the proportional share of the routing API's total route duration. Traffic variation, driver breaks, and operational delays are not modeled.
- Weather is selected from hourly forecast data nearest to the estimated checkpoint ETA.
- Weather requests are cached on a 0.1-degree coordinate grid.
- Forecast availability is limited by the upstream forecast provider (approximately 16 days in the current implementation).
- Risk mileage is attributed to the segment ending at each checkpoint.
- Missing weather data is represented as Unknown and does not qualify a route for recommendation.
- Mapbox's standard `driving` profile is not a truck/HGV routing profile.

## Future work

- Integrate a truck-aware routing provider with vehicle dimensions, weight, height, and road restrictions.
- Incorporate traffic, rest stops, and operational constraints into ETA estimation.
- Calibrate risk thresholds against historical weather and road-condition data.
- Add alerts for changing weather conditions along a planned route.
- Expand end-to-end and deployment integration tests.

---

**RouteGuard — Plan smarter. Anticipate weather. Reduce route risk.**
