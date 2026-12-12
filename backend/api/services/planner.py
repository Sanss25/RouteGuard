
"""Orchestrates routing -> checkpoints -> weather -> risk -> recommendation."""
from datetime import timedelta
from .. import geometry, risk, recommendation
from . import routing, weather

HEAT_HOURS = 49   # 0..48
HEAT_INTERVAL_MILES = 25


def plan(origin, dest, depart_utc, load_lb, interval):
    routes = routing.get_routes(origin, dest)

    for rt in routes:
        rt["checkpoints"] = geometry.build_checkpoints(
            rt["coords"], rt["distance_miles"], rt["duration_s"], interval
        )

    # Generate denser heatmap points every 5 miles along each route.
    heat_samples = []

    for rt in routes:
        coords = rt["coords"]
        cum = geometry.cumulative(coords)
        geom_total = cum[-1]
        route_miles = rt["distance_miles"]

        if geom_total <= 0 or route_miles <= 0:
            continue

        distance = 0.0
        while distance < route_miles:
            fraction = distance / route_miles
            lon, lat = geometry.point_at(
                coords, cum, fraction * geom_total
            )
            heat_samples.append((lat, lon))
            distance += HEAT_INTERVAL_MILES

        # Always include the destination.
        lon, lat = coords[-1]
        heat_samples.append((lat, lon))

    # Fetch weather for checkpoints and heatmap samples.
    pts = (
        [(c["lat"], c["lon"]) for rt in routes for c in rt["checkpoints"]]
        + heat_samples
    )
    wx = weather.fetch_points(pts)

    # Calculate checkpoint risk (unchanged).
    for rt in routes:
        for c in rt["checkpoints"]:
            series = wx.get((c["lat"], c["lon"]))
            eta = depart_utc + timedelta(seconds=c["eta_offset_s"])
            vals = weather.at(series, eta)
            c["eta"] = eta.isoformat()

            if vals is None:
                c.update(
                    level=None,
                    level_name="Unknown",
                    weather=None,
                    reasons=["No forecast data"],
                )
            else:
                a = risk.assess(*vals, load_lb)
                c.update(
                    level=int(a.level),
                    level_name=a.level.name,
                    reasons=a.reasons,
                    weather={
                        "wind_mph": vals[0],
                        "rain_in_hr": vals[1],
                        "snow_in_hr": vals[2],
                    },
                )

        rt["summary"] = recommendation.summarize(rt["checkpoints"])
        rt["duration_s"] = round(rt["duration_s"])
        rt["arrival"] = (
            depart_utc + timedelta(seconds=rt["duration_s"])
        ).isoformat()
        rt["distance_miles"] = round(rt["distance_miles"], 1)

    # Calculate 49-hour weather risk at every dense heatmap point.
    heat = {}

    for lat, lon in heat_samples:
        series = wx.get((lat, lon))

        hours = []
        for h in range(HEAT_HOURS):
            vals = weather.at(
                series, depart_utc + timedelta(hours=h)
            )
            hours.append(
                None if vals is None
                else int(risk.assess(*vals, load_lb).level)
            )

        heat[(round(lat, 4), round(lon, 4))] = {
            "lat": lat,
            "lon": lon,
            "levels": hours,
        }

    best_id, why = recommendation.recommend(routes)

    return {
        "recommended_id": best_id,
        "why": why,
        "routes": routes,
        "heatmap": {
            "hours": HEAT_HOURS,
            "points": list(heat.values()),
        },
        "assumptions": ASSUMPTIONS,
    }


ASSUMPTIONS = [
    "Checkpoint ETA = departure + (checkpoint mile / route miles) * routing-API duration.",
    "Weather is the hourly forecast nearest the ETA; points are cached on a 0.1-degree grid.",
    "Each checkpoint owns half the distance to each neighbour; risk miles use that ownership.",
    "Average risk = mile-weighted mean of levels (Low=0 ... No Travel=4).",
    "Ranking: no-travel miles, severe miles, high miles, average risk, duration.",
    "Boundaries are lower-inclusive (e.g. wind 35.0 is High).",
]
