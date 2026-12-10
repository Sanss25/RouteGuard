"""Pure risk logic. No Django imports. All thresholds live here.

Boundary convention: lower bound inclusive (wind 35.0 is High, rain 0.25 is High).
Rain/snow 'No Travel' is strictly greater than the top Severe bound (spec: >1.00, >3.0);
wind 'No Travel' is >= 55 (spec).
"""
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Optional


class Level(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


# (moderate_start, high_start, severe_start, no_travel_threshold, no_travel_inclusive)
WIND = (25.0, 35.0, 45.0, 55.0, True)     # mph
RAIN = (0.10, 0.25, 0.50, 1.00, False)    # in/hr
SNOW = (0.5, 1.0, 2.0, 3.0, False)        # in/hr


def _classify(v: float, t: tuple) -> Level:
    mod, high, sev, nt, nt_incl = t
    if (v >= nt) if nt_incl else (v > nt):
        return Level.NO_TRAVEL
    if v >= sev:
        return Level.SEVERE
    if v >= high:
        return Level.HIGH
    if v >= mod:
        return Level.MODERATE
    return Level.LOW


def wind_level(mph: float) -> Level: return _classify(mph, WIND)
def rain_level(inhr: float) -> Level: return _classify(inhr, RAIN)
def snow_level(inhr: float) -> Level: return _classify(inhr, SNOW)


@dataclass
class Assessment:
    level: Level
    wind: Level
    rain: Level
    snow: Level
    reasons: list = field(default_factory=list)


def assess(wind_mph: Optional[float], rain_in_hr: Optional[float],
           snow_in_hr: Optional[float], load_lb: float) -> Assessment:
    """Final level = max(wind, rain, snow), then load rules can only escalate."""
    w = wind_level(wind_mph or 0.0)
    r = rain_level(rain_in_hr or 0.0)
    s = snow_level(snow_in_hr or 0.0)
    level = Level(max(w, r, s))
    reasons = []
    wm = wind_mph or 0.0
    if wm >= 55:
        level = Level.NO_TRAVEL
        reasons.append("Wind >= 55 mph: no travel for any load")
    elif 45 <= wm < 55 and load_lb > 30_000:
        level = Level.NO_TRAVEL
        reasons.append("Wind 45-54 mph with load > 30,000 lb: no travel")
    elif 35 <= wm < 45 and load_lb > 40_000:
        level = Level(max(level, Level.SEVERE))
        reasons.append("Wind 35-44 mph with load > 40,000 lb: severe")
    return Assessment(level, w, r, s, reasons)
