from datetime import datetime, timezone
from api.services import weather


def _entry(t, ws, temp, mm1=None, mm6=None):
    data = {"instant": {"details": {"wind_speed": ws, "air_temperature": temp}}}
    if mm1 is not None: data["next_1_hours"] = {"details": {"precipitation_amount": mm1}}
    if mm6 is not None: data["next_6_hours"] = {"details": {"precipitation_amount": mm6}}
    return {"time": t, "data": data}


PAYLOAD = {"properties": {"timeseries": [
    _entry("2026-12-12T10:00:00Z", 10.0, 5.0, mm1=2.54),     # rain, 0.1 in/hr, 22.4 mph
    _entry("2026-12-12T11:00:00Z", 20.0, -3.0, mm1=2.54),    # snow, 1.0 in/hr
    _entry("2026-12-12T12:00:00Z", 5.0, 4.0, mm6=12.0),      # 6h total -> 2 mm/h
    _entry("2026-12-12T18:00:00Z", 5.0, 4.0, mm6=0.0),
]}}


def test_metno_units_and_rain_snow_split():
    s = weather.parse_metno(PAYLOAD)
    assert s["start"] == datetime(2026, 12, 12, 10, tzinfo=timezone.utc)
    assert len(s["wind"]) == 9                                  # 10:00..18:00 hourly
    assert round(s["wind"][0], 1) == 22.4
    assert round(s["rain"][0], 2) == 0.10 and s["snow"][0] == 0
    assert s["rain"][1] == 0 and round(s["snow"][1], 2) == 1.0
    assert round(s["rain"][3], 3) == round(2 * 0.0393701, 3)    # held 6h average
    assert weather.at(s, datetime(2026, 12, 12, 11, 20, tzinfo=timezone.utc))[2] > 0.9
