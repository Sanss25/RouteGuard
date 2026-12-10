"""Route summary + ranking. Pure Python."""
from .risk import Level


def summarize(checkpoints):
    """checkpoints: dicts with 'level' (int or None) and 'owned_miles'."""
    miles = {lv: 0.0 for lv in Level}
    weighted, covered = 0.0, 0.0
    unknown = 0.0
    for c in checkpoints:
        if c["level"] is None:
            unknown += c["owned_miles"]
            continue
        miles[Level(c["level"])] += c["owned_miles"]
        weighted += c["level"] * c["owned_miles"]
        covered += c["owned_miles"]
    worst = max((c["level"] for c in checkpoints if c["level"] is not None), default=0)
    return {
        "no_travel_miles": round(miles[Level.NO_TRAVEL], 2),
        "severe_miles": round(miles[Level.SEVERE], 2),
        "high_miles": round(miles[Level.HIGH], 2),
        "moderate_miles": round(miles[Level.MODERATE], 2),
        "low_miles": round(miles[Level.LOW], 2),
        "unknown_miles": round(unknown, 2),
        "avg_risk": round(weighted / covered, 3) if covered else 0.0,
        "worst_level": worst,
    }


def rank_key(route):
    """Priority: (no-travel miles), severe, high, avg risk, duration.
    No-travel miles come first because they are strictly worse than Severe."""
    s = route["summary"]
    return (s["no_travel_miles"], s["severe_miles"], s["high_miles"],
            s["avg_risk"], route["duration_s"])


def recommend(routes):
    """Recommend only among routes with complete checkpoint weather coverage.

    Incomplete routes remain in the response for display, but are not eligible
    to be recommended. If every route is incomplete, return no recommendation.
    """
    eligible = [
        r for r in routes
        if r["summary"].get("unknown_miles", 0) <= 1e-6
    ]
    ineligible = [r for r in routes if r not in eligible]

    ordered = sorted(eligible, key=rank_key)
    for rank, r in enumerate(ordered, 1):
        r["rank"] = rank
        r["recommended"] = rank == 1

    for r in ineligible:
        r["rank"] = None
        r["recommended"] = False

    if not ordered:
        return None, ["No route has complete weather coverage; no recommendation made."]

    best = ordered[0]
    why = []
    if len(ordered) > 1:
        alt = ordered[1]
        for field, label in [("no_travel_miles", "no-travel"), ("severe_miles", "severe"),
                             ("high_miles", "high-risk")]:
            if best["summary"][field] < alt["summary"][field]:
                why.append(f"fewer {label} miles ({best['summary'][field]} vs {alt['summary'][field]})")
                break
        else:
            if best["summary"]["avg_risk"] < alt["summary"]["avg_risk"]:
                why.append("lower average risk")
            else:
                why.append("shortest travel time among equally risky routes")
    elif ineligible:
        why.append("only route with complete weather coverage")
    return best["id"], why
