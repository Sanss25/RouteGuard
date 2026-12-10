from django.views.decorators.csrf import csrf_exempt
import json
from datetime import datetime, timezone
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from .services import routing, planner

ALLOWED_INTERVALS = (10, 25, 50)


def _err(msg, status=400):
    return JsonResponse({"error": msg}, status=status)


@require_GET
def health(request):
    return JsonResponse({"ok": True})


@require_GET
def geocode(request):
    q = request.GET.get("q", "").strip()
    if len(q) < 2:
        return JsonResponse({"results": []})
    try:
        return JsonResponse({"results": routing.geocode(q)})
    except routing.UpstreamError as e:
        return _err(str(e), 502)

@csrf_exempt
@require_POST
def plan_view(request):
    try:
        b = json.loads(request.body)
        origin = (float(b["origin"]["lon"]), float(b["origin"]["lat"]))
        dest = (float(b["destination"]["lon"]), float(b["destination"]["lat"]))
        load = float(b["load_lb"])
        interval = int(b.get("interval_miles", 25))
        depart = datetime.fromisoformat(b["departure"].replace("Z", "+00:00"))
    except (KeyError, ValueError, TypeError, json.JSONDecodeError):
        return _err("Invalid body: need origin, destination {lat,lon}, departure (ISO), load_lb, interval_miles")
    if depart.tzinfo is None:
        depart = depart.replace(tzinfo=timezone.utc)
    depart = depart.astimezone(timezone.utc)
    if interval not in ALLOWED_INTERVALS:
        return _err("interval_miles must be 10, 25 or 50")
    if load < 0 or load > 120_000:
        return _err("load_lb out of range")
    try:
        return JsonResponse(planner.plan(origin, dest, depart, load, interval))
    except routing.UpstreamError as e:
        return _err(str(e), 502)
