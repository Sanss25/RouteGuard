"""Hourly weather with a provider fallback.

Primary:  Open-Meteo (batched, free tier is limited per IP; optional OPEN_METEO_API_KEY).
Fallback: MET Norway locationforecast (free, no key, needs a descriptive User-Agent).
Both are normalised to the same series shape in mph / inches per hour:
    {'start': datetime(UTC), 'wind': [...], 'rain': [...], 'snow': [...]}  (hourly)
"""
import logging
import os
import time
import requests
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from django.core.cache import cache

log = logging.getLogger(__name__)
OM_URL = "https://api.open-meteo.com/v1/forecast"
OM_KEY_URL = "https://customer-api.open-meteo.com/v1/forecast"
MET_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
CHUNK = 20
TTL = 60 * 30
VARS = "wind_speed_10m,rain,snowfall"
MS_TO_MPH = 2.23694
MM_TO_IN = 0.0393701
SNOW_RATIO = 10.0      # 1 in of water equivalent -> 10 in of snow (assumption)


def _key(lat, lon, start):
    return f"wx:{start}:{round(lat, 1)}:{round(lon, 1)}"   # ~7 mi grid, shared across routes


# ---------------------------------------------------------------- Open-Meteo
def _om_get(params):
    key = os.environ.get("OPEN_METEO_API_KEY")
    url = OM_KEY_URL if key else OM_URL
    if key:
        params = {**params, "apikey": key}
    last = None
    for attempt in range(3):
        r = requests.get(url, params=params, timeout=20)
        if r.status_code == 200:
            return r.json()
        last = f"HTTP {r.status_code}: {r.text[:200]}"
        if "Daily API request limit" in r.text:       # retrying cannot help today
            cache.set("om_blocked", True, 600)
            break
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(1.5 * (attempt + 1))
            continue
        break
    raise RuntimeError(last)


def _om_series(d):
    h = d["hourly"]
    return {"start": datetime.fromisoformat(h["time"][0]).replace(tzinfo=timezone.utc),
            "wind": h["wind_speed_10m"], "rain": h["rain"], "snow": h["snowfall"]}


# ---------------------------------------------------------------- MET Norway
def parse_metno(payload):
    """Convert a locationforecast response into an hourly series (see module doc).
    Precip is mm of water over the next 1h (or next 6h / 6). Below ~0 C it counts as snow."""
    ts = payload["properties"]["timeseries"]
    rows = []
    for e in ts:
        t = datetime.fromisoformat(e["time"].replace("Z", "+00:00"))
        inst = e["data"]["instant"]["details"]
        if "next_1_hours" in e["data"]:
            mm = e["data"]["next_1_hours"]["details"].get("precipitation_amount", 0.0)
        elif "next_6_hours" in e["data"]:
            mm = e["data"]["next_6_hours"]["details"].get("precipitation_amount", 0.0) / 6
        else:
            mm = 0.0
        rows.append((t, inst.get("wind_speed", 0.0), inst.get("air_temperature", 5.0), mm))
    start = rows[0][0].replace(minute=0, second=0, microsecond=0)
    end = rows[-1][0]
    wind, rain, snow = [], [], []
    i, t = 0, start
    while t <= end:                      # step hourly, holding the latest known value
        while i + 1 < len(rows) and rows[i + 1][0] <= t:
            i += 1
        _, ws, temp, mm = rows[i]
        water_in = mm * MM_TO_IN
        wind.append(ws * MS_TO_MPH)
        if temp <= 0.0:
            rain.append(0.0); snow.append(water_in * SNOW_RATIO)
        else:
            rain.append(water_in); snow.append(0.0)
        t += timedelta(hours=1)
    return {"start": start, "wind": wind, "rain": rain, "snow": snow}


def _metno_one(cell):
    ua = os.environ.get("METNO_USER_AGENT", "RouteGuard/1.0 (set METNO_USER_AGENT to your contact email)")
    r = requests.get(MET_URL, params={"lat": round(cell[0], 2), "lon": round(cell[1], 2)},
                     headers={"User-Agent": ua}, timeout=20)
    if r.status_code != 200:
        raise RuntimeError(f"MET Norway HTTP {r.status_code}")
    return parse_metno(r.json())


def _metno_many(cells, errors):
    out = {}

    def run(c):
        try:
            return c, _metno_one(c)
        except Exception as e:
            log.error("MET Norway failed for %s: %s", c, e)
            errors.append(str(e))
            return c, None
    with ThreadPoolExecutor(max_workers=8) as ex:
        for c, s in ex.map(run, cells):
            out[c] = s
    return out


# ---------------------------------------------------------------- public API
def fetch_points(points, start_date, end_date, errors=None):
    """points: [(lat, lon)]. Returns {(lat, lon): series | None}. Failures go to `errors`."""
    errors = errors if errors is not None else []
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
    got = {}

    # 1) Open-Meteo (skipped for 10 min after a daily-limit error)
    if not cache.get("om_blocked"):
        for i in range(0, len(cells), CHUNK):
            chunk = cells[i:i + CHUNK]
            try:
                data = _om_get({
                    "latitude": ",".join(str(c[0]) for c in chunk),
                    "longitude": ",".join(str(c[1]) for c in chunk),
                    "hourly": VARS, "wind_speed_unit": "mph", "precipitation_unit": "inch",
                    "timezone": "UTC", "start_date": start_date, "end_date": end_date})
                data = data if isinstance(data, list) else [data]
                for cell, d in zip(chunk, data):
                    if d and "hourly" in d:
                        got[cell] = _om_series(d)
            except Exception as e:
                log.error("Open-Meteo request failed: %s", e)
                if cache.get("om_blocked"):
                    break

    # 2) MET Norway for whatever is still missing
    todo = [c for c in cells if c not in got]
    if todo:
        log.warning("Falling back to MET Norway for %d cells", len(todo))
        for c, s in _metno_many(todo, errors).items():
            if s:
                got[c] = s

    for cell, series in got.items():
        cache.set(_key(*cell, start_date), series, TTL)
    for cell in cells:
        for p in uniq[cell]:
            result[p] = got.get(cell)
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
