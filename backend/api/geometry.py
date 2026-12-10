"""Geometry helpers: cumulative distance, checkpoint placement, mile attribution."""
import math

R_MILES = 3958.8


def haversine(a, b):
    """a, b = (lon, lat). Returns miles."""
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * R_MILES * math.asin(math.sqrt(h))


def cumulative(coords):
    cum = [0.0]
    for i in range(1, len(coords)):
        cum.append(cum[-1] + haversine(coords[i - 1], coords[i]))
    return cum


def point_at(coords, cum, d):
    """Interpolate (lon, lat) at geometric distance d along the line."""
    if d <= 0:
        return coords[0]
    if d >= cum[-1]:
        return coords[-1]
    lo, hi = 0, len(cum) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if cum[mid] <= d:
            lo = mid
        else:
            hi = mid
    seg = cum[hi] - cum[lo]
    f = 0 if seg == 0 else (d - cum[lo]) / seg
    return (coords[lo][0] + f * (coords[hi][0] - coords[lo][0]),
            coords[lo][1] + f * (coords[hi][1] - coords[lo][1]))


def build_checkpoints(coords, total_miles, total_seconds, interval_miles):
    """Checkpoints at 0, k*interval, ..., end. Distances are scaled to the routing
    API's reported total so ETA = fraction_of_route * API duration."""
    cum = cumulative(coords)
    geom_total = cum[-1] or 1e-9
    scale = total_miles / geom_total
    dists = [0.0]
    d = interval_miles
    while d < total_miles - 1e-6:
        dists.append(d)
        d += interval_miles
    dists.append(total_miles)
    # tiny final stub (< 20% of interval) merges into the end checkpoint
    if len(dists) > 2 and dists[-1] - dists[-2] < 0.2 * interval_miles:
        dists.pop(-2)
    cps = []
    for i, dm in enumerate(dists):
        lon, lat = point_at(coords, cum, dm / scale)
        cps.append({
            "index": i,
            "mile": round(dm, 2),
            "lat": lat,
            "lon": lon,
            "eta_offset_s": (dm / total_miles) * total_seconds if total_miles else 0.0,
        })
    attribute_miles(cps, total_miles)
    return cps


def attribute_miles(cps, total_miles):
    """Attribute each interval to its ending checkpoint.

    The origin checkpoint owns zero miles. Every later checkpoint owns the
    distance from the previous checkpoint to itself. This matches the
    assessment's ending-checkpoint attribution rule and sums to route miles.
    """
    previous = 0.0
    for c in cps:
        mile = float(c["mile"])
        c["owned_miles"] = max(0.0, mile - previous)
        previous = mile
    # Protect against small rounding differences in checkpoint mile values.
    if cps:
        cps[-1]["owned_miles"] += max(0.0, total_miles - previous)
