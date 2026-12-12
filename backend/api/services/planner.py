"""Orchestrates routing -> checkpoints -> weather -> risk -> recommendation."""
from datetime import timedelta
from .. import geometry, risk, recommendation
from . import routing, weather

HEAT_HOURS = 49   # 0..48


def plan(origin, dest, depart_utc, load_lb, interval):
    routes = routing.get_routes(origin, dest)
    for rt in routes:
        rt["checkpoints"] = geometry.build_checkpoints(
            rt["coords"], rt["distance_miles"], rt["duration_s"], interval)
    pts = [(c["lat"], c["lon"]) for rt in routes for c in rt["checkpoints"]]
    # request only the days we need: departure day .. (departure + longest trip, min 48h) + 1 day
    span = max(max(rt["duration_s"] for rt in routes), 48 * 3600)
    start_date = depart_utc.date().isoformat()
    end_date = (depart_utc + timedelta(seconds=span, days=1)).date().isoformat()
    wx_errors = []
    wx = weather.fetch_points(pts, start_date, end_date, wx_errors)

    heat = {}
    for rt in routes:
        for c in rt["checkpoints"]:
            series = wx.get((c["lat"], c["lon"]))
            eta = depart_utc + timedelta(seconds=c["eta_offset_s"])
            vals = weather.at(series, eta)
            c["eta"] = eta.isoformat()
            if vals is None:
                c.update(level=None, level_name="Unknown", weather=None, reasons=["No forecast data"])
            else:
                a = risk.assess(*vals, load_lb)
                c.update(level=int(a.level), level_name=a.level.name, reasons=a.reasons,
                         weather={"wind_mph": vals[0], "rain_in_hr": vals[1], "snow_in_hr": vals[2]})
            # heatmap: risk at each forecast hour h after departure (same load rules)
            hours = []
            for h in range(HEAT_HOURS):
                v = weather.at(series, depart_utc + timedelta(hours=h))
                hours.append(None if v is None else int(risk.assess(*v, load_lb).level))
            heat[(round(c["lat"], 1), round(c["lon"], 1))] = {
                "lat": c["lat"], "lon": c["lon"], "levels": hours}
        rt["summary"] = recommendation.summarize(rt["checkpoints"])
        rt["duration_s"] = round(rt["duration_s"])
        rt["arrival"] = (depart_utc + timedelta(seconds=rt["duration_s"])).isoformat()
        rt["distance_miles"] = round(rt["distance_miles"], 1)
    best_id, why = recommendation.recommend(routes)
    return {"recommended_id": best_id, "why": why, "routes": routes,
            "heatmap": {"hours": HEAT_HOURS, "points": list(heat.values())},
            "weather_errors": sorted(set(wx_errors)), "assumptions": ASSUMPTIONS}


ASSUMPTIONS = [
    "Checkpoint ETA = departure + (checkpoint mile / route miles) * routing-API duration.",
    "Weather is the hourly forecast nearest the ETA; points are cached on a 0.1-degree grid.",
    "Each checkpoint owns half the distance to each neighbour; risk miles use that ownership.",
    "Average risk = mile-weighted mean of levels (Low=0 ... No Travel=4).",
    "Ranking: no-travel miles, severe miles, high miles, average risk, duration.",
    "Boundaries are lower-inclusive (e.g. wind 35.0 is High).",
]
