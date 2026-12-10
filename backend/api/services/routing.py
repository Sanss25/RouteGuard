"""Mapbox Directions + Geocoding. Mapbox returns the primary route plus up to 2
alternatives (3 total) on long distances, unlike ORS which caps alternatives at 100 km."""
import requests
from django.conf import settings

M_PER_MILE = 1609.344
TIMEOUT = 15


class UpstreamError(Exception):
    pass


def geocode(query, limit=5):
    r = requests.get(
        f"https://api.mapbox.com/geocoding/v5/mapbox.places/{requests.utils.quote(query)}.json",
        params={"access_token": settings.MAPBOX_TOKEN, "limit": limit, "country": "us,ca,mx"},
        timeout=TIMEOUT)
    if r.status_code != 200:
        raise UpstreamError(f"geocoding failed ({r.status_code})")
    return [{"label": f["place_name"], "lon": f["center"][0], "lat": f["center"][1]}
            for f in r.json().get("features", [])]


def get_routes(origin, dest, want=3):
    """origin/dest = (lon, lat). Returns list of {id, coords, distance_miles, duration_s, summary}."""
    coords = f"{origin[0]},{origin[1]};{dest[0]},{dest[1]}"
    r = requests.get(
        f"https://api.mapbox.com/directions/v5/mapbox/driving/{coords}",
        params={"access_token": settings.MAPBOX_TOKEN, "alternatives": "true",
                "geometries": "geojson", "overview": "full", "steps": "false"},
        timeout=TIMEOUT)
    if r.status_code != 200:
        raise UpstreamError(f"routing failed ({r.status_code})")
    out = []
    for i, rt in enumerate(r.json().get("routes", [])[:want]):
        out.append({
            "id": f"route-{i + 1}",
            "coords": rt["geometry"]["coordinates"],
            "distance_miles": rt["distance"] / M_PER_MILE,
            "duration_s": rt["duration"],
            "via": rt.get("legs", [{}])[0].get("summary", ""),
        })
    if not out:
        raise UpstreamError("no route found")
    return out
