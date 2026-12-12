
"""Open-Meteo hourly forecast, batched + cached."""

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
    result = {}
    missing = []

    for point in points:
        hit = cache.get(_key(*point))
        if hit is not None:
            result[point] = hit
        else:
            missing.append(point)

    unique_cells = {}
    for point in missing:
        cell = (round(point[0], 1), round(point[1], 1))
        unique_cells.setdefault(cell, []).append(point)

    cells = list(unique_cells)

    for i in range(0, len(cells), CHUNK):
        chunk = cells[i:i + CHUNK]
        data = None

        try:
            response = requests.get(
                URL,
                params={
                    "latitude": ",".join(str(c[0]) for c in chunk),
                    "longitude": ",".join(str(c[1]) for c in chunk),
                    "hourly": VARS,
                    "wind_speed_unit": "mph",
                    "precipitation_unit": "inch",
                    "timezone": "UTC",
                    "forecast_days": 16,
                },
                timeout=12,
            )

            if response.status_code == 429:
                print("OPEN_METEO_RATE_LIMIT: request skipped")
            else:
                response.raise_for_status()
                data = response.json()

        except requests.RequestException as error:
            print("OPEN_METEO_ERROR:", repr(error))

        if data is None:
            data = [None] * len(chunk)
        elif isinstance(data, dict):
            data = [data]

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

    return None if any(value is None for value in values) else values
