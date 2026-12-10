# Weather-Aware Truck Routing (React + Django)

Plan 3 routes, sample weather at each checkpoint's **ETA**, score risk with the load rules, recommend the safest route, and scrub a 0-48h weather heatmap.

## Run locally
**Backend**
    cd backend && pip install -r requirements.txt
    export MAPBOX_TOKEN=...        # free Mapbox token
    pytest && python manage.py runserver
**Frontend**
    cd frontend && cp .env.example .env && npm install && npm run dev

## Architecture
- `backend/api/risk.py` pure risk rules (no Django), unit tested at every boundary
- `backend/api/geometry.py` checkpoints, ETA, mile attribution
- `backend/api/recommendation.py` ranking
- `backend/api/services/` routing (Mapbox), weather (Open-Meteo, batched + cached), planner (orchestration)
- `frontend/src` React + TS + TanStack Query + MapLibre. The heatmap stores all 49 hours as feature properties, so the slider only swaps a paint expression (no data reload).

## API
- GET /api/geocode?q=...
- POST /api/plan {origin:{lat,lon}, destination:{lat,lon}, departure:ISO, load_lb, interval_miles: 10|25|50}

## Assumptions / tradeoffs
- ETA = departure + (checkpoint mile / route miles) x API duration (no traffic/rest stops).
- Forecast = hourly value nearest the ETA; cached on a 0.1-degree grid. Max ~16 days ahead.
- Each checkpoint owns the segment from the previous checkpoint to itself; risk miles are attributed to the ending checkpoint.
- Average risk = mile-weighted mean (Low=0 ... No Travel=4). No-travel miles rank before Severe.
- Boundaries lower-inclusive (wind 35.0 = High). Rain >1.00 and snow >3.0 are No Travel; wind >=55.
- Mapbox `driving` is automotive routing, not truck-restricted/HGV routing. The app must not be represented as truck-compliant routing until a truck-aware provider/profile is integrated.
- Heatmap currently uses checkpoint points; route-corridor densification is the next planned improvement. Routes with any unknown weather miles remain visible but are excluded from recommendation eligibility.

## Deploy
Backend: Render/Railway (`Procfile`; set MAPBOX_TOKEN, DJANGO_SECRET_KEY, DJANGO_DEBUG=0, ALLOWED_HOSTS, CORS_ORIGINS). Frontend: Vercel (`VITE_API_URL`).
