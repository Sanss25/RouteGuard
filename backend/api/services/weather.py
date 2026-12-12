
"""Open-Meteo hourly forecast, batched + cached.
Units forced to mph / inch so they match the risk rules.
"""

import time
import requests
from datetime import datetime, timezone
from django.core.cache import cache

URL = "https://api.open-meteo.com/v1/forecast"
CHUNK = 40
TTL = 60 * 60 * 3
VARS = "wind_speed_10m,rain,snowfall"


def _key(lat, lon):
    return f"wx:{round(lat, 1)}:{round(lon, 1)}"


def fetch_points(points):
    """Fetch hourly forecasts for points.

    Returns:
        {(lat, lon): series | None}

    Each series contains:
        start: datetime in UTC
        wind: hourly wind speeds in mph
        rain: hourly rainfall in inches
        snow: hourly snowfall in inches
    """

    result = {}
    missing = []

    # Check cache first.
    for point in points:
        hit = cache.get(_key(*point))
        if hit is not None:
            result[point] = hit
        else:
            missing.append(point)

    # Group coordinates by rounded 0.1-degree grid cells.
    unique_cells = {}

    for point in missing:
        cell = (round(point[0], 1), round(point[1], 1))
        unique_cells.setdefault(cell, []).append(point)

    cells = list(unique_cells)

    # Fetch uncached coordinates in batches.
    for i in range(0, len(cells), CHUNK):
        chunk = cells[i:i + CHUNK]
        data = None

        for attempt in range(3):
            try:
                response = requests.get(
                    URL,
                    params={
                        "latitude": ",".join(str(cell[0]) for cell in chunk),
                        "longitude": ",".join(str(cell[1]) for cell in chunk),
                        "hourly": VARS,
                        "wind_speed_unit": "mph",
                        "precipitation_unit": "inch",
                        "timezone": "UTC",
                        "forecast_days": 16,
                    },
                    timeout=30,
                )

                if response.status_code == 429:
                    try:
                        wait = min(
                            int(response.headers.get("Retry-After", 5 * (attempt + 1))),
                            20,
                        )
                    except ValueError:
                        wait = 5 * (attempt + 1)

                    print(f"OPEN_METEO_RATE_LIMIT: retrying in {wait}s")
                    time.sleep(wait)
                    continue

                response.raise_for_status()
                data = response.json()
                break

            except requests.RequestException as error:
                print("OPEN_METEO_ERROR:", repr(error))
                break

        # Normalize failed or successful responses.
        if data is None:
            data = [None] * len(chunk)
        elif isinstance(data, dict):
            data = [data]

        print("OPEN_METEO_RESPONSE_COUNT:", len(data))
        print("OPEN_METEO_CHUNK_COUNT:", len(chunk))

        # Store forecasts in cache and map them to original points.
        for cell, forecast in zip(chunk, data):
            series = None

            if forecast and forecast.get("hourly"):
                try:
                    hourly = forecast["hourly"]

                    series = {
                        "start": datetime.fromisoformat(
                            hourly["time"][0]
                        ).replace(tzinfo=timezone.utc),
                        "wind": hourly["wind_speed_10m"],
                        "rain": hourly["rain"],
                        "snow": hourly["snowfall"],
                    }

                    cache.set(_key(*cell), series, TTL)

                except (KeyError, IndexError, TypeError, ValueError) as error:
                    print("OPEN_METEO_PARSE_ERROR:", repr(error))

            for point in unique_cells[cell]:
                result[point] = series

    return result


def at(series, when_utc):
    """Return (wind, rain, snow) at the nearest hour, or None."""

    if not series:
        return None

    index = round(
        (when_utc - series["start"]).total_seconds() / 3600
    )

    if index < 0 or index >= len(series["wind"]):
        return None

    values = (
        series["wind"][index],
        series["rain"][index],
        series["snow"][index],
    )

    if any(value is None for value in values):
        return None

    return values
