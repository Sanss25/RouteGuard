"""Open-Meteo hourly forecast, batched + cached.
Units forced to mph / inch so they match the risk rules."""
import logging
import time
import requests
from datetime import datetime, timezone
from django.core.cache import cache

URL = "https://api.open-meteo.com/v1/forecast"
CHUNK = 20          # coordinates per request (keeps URL short and call weight low)
log = logging.getLogger(__name__)
TTL = 60 * 30
VARS = "wind_speed_10m,rain,snowfall"


def _key(lat, lon, start):
    return f"wx:{start}:{round(lat, 1)}:{round(lon, 1)}"   # ~7 mi grid; shared across routes


def _get(params):
    """GET with retry/backoff on 429/5xx. Raises on final failure."""
    last = None
    for attempt in range(3):
        r = requests.get(URL, params=params, timeout=20)
        if r.status_code == 200:
            return r.json()
        last = f"HTTP {r.status_code}: {r.text[:200]}"
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(1.5 * (attempt + 1))
            continue
        break
    raise RuntimeError(last)


def fetch_points(points, start_date, end_date, errors=None):
    """points: list of (lat, lon); start_date/end_date: 'YYYY-MM-DD' (UTC). Failure
    reasons are appended to `errors`. Returns {(lat,lon): series|None}, where series =
    {'start': datetime(UTC), 'wind': [...], 'rain': [...], 'snow': [...]} hourly."""
    result, missing = {}, []
    for p in points:
        hit = cache.get(_key(*p, start_date))
        if hit:
            result[p] = hit
        else:
            missing.append(p)
    uniq = {}
    for p in missing:
        uniq.setdefault((round(p[0], 1), round(p[1], 1)), []).append(p)
    cells = list(uniq)
    for i in range(0, len(cells), CHUNK):
        chunk = cells[i:i + CHUNK]
        try:
            data = _get({
                "latitude": ",".join(str(c[0]) for c in chunk),
                "longitude": ",".join(str(c[1]) for c in chunk),
                "hourly": VARS, "wind_speed_unit": "mph", "precipitation_unit": "inch",
                "timezone": "UTC", "start_date": start_date, "end_date": end_date})
            data = data if isinstance(data, list) else [data]
        except Exception as e:
            log.error("Open-Meteo request failed: %s", e)
            if errors is not None:
                errors.append(str(e))
            data = [None] * len(chunk)        # partial failure: those points become 'unknown'
        for cell, d in zip(chunk, data):
            series = None
            if d and "hourly" in d:
                h = d["hourly"]
                series = {
                    "start": datetime.fromisoformat(h["time"][0]).replace(tzinfo=timezone.utc),
                    "wind": h["wind_speed_10m"], "rain": h["rain"], "snow": h["snowfall"]}
                cache.set(_key(*cell, start_date), series, TTL)
            for p in uniq[cell]:
                result[p] = series
    return result


def at(series, when_utc):
    """(wind, rain, snow) at the hour nearest to when_utc, or None if outside range."""
    if not series:
        return None
    idx = round((when_utc - series["start"]).total_seconds() / 3600)
    if idx < 0 or idx >= len(series["wind"]):
        return None
    vals = (series["wind"][idx], series["rain"][idx], series["snow"][idx])
    return None if any(v is None for v in vals) else vals
