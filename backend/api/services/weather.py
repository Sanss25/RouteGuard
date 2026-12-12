"""Open-Meteo hourly forecast, batched + cached.
Units forced to mph / inch so they match the risk rules."""
import requests
from datetime import datetime, timezone
from django.core.cache import cache

URL = "https://api.open-meteo.com/v1/forecast"
CHUNK = 40          # coordinates per request (keeps URL short)
TTL = 60 * 30
VARS = "wind_speed_10m,rain,snowfall"


def _key(lat, lon):
    return f"wx:{round(lat, 1)}:{round(lon, 1)}"   # ~7 mi grid; shared across routes


def fetch_points(points):
    """points: list of (lat, lon). Returns {(lat,lon): series|None}, where series =
    {'start': datetime(UTC), 'wind': [...], 'rain': [...], 'snow': [...]} hourly."""
    result, missing = {}, []
    for p in points:
        hit = cache.get(_key(*p))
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
            r = requests.get(URL, params={
                "latitude": ",".join(str(c[0]) for c in chunk),
                "longitude": ",".join(str(c[1]) for c in chunk),
                "hourly": VARS, "wind_speed_unit": "mph", "precipitation_unit": "inch",
                "timezone": "UTC", "forecast_days": 16}, timeout=15)
            r.raise_for_status()
            data = r.json()
            print("OPEN_METEO_RESPONSE_TYPE:", type(data).__name__)
            print("OPEN_METEO_RESPONSE_COUNT:", len(data) if isinstance(data, list) else 1)
            print("OPEN_METEO_CHUNK_COUNT:", len(chunk))
            data = data if isinstance(data, list) else [data]
        except Exception as e:
            print("OPEN_METEO_ERROR:", repr(e))
            data = [None] * len(chunk)       # partial failure: those points become 'unknown'
        for cell, d in zip(chunk, data):
            series = None
            if d and "hourly" in d:
                h = d["hourly"]
                series = {
                    "start": datetime.fromisoformat(h["time"][0]).replace(tzinfo=timezone.utc),
                    "wind": h["wind_speed_10m"], "rain": h["rain"], "snow": h["snowfall"]}
                cache.set(_key(*cell), series, TTL)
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
