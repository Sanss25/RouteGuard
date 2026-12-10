import pytest
from api import geometry, recommendation as rec

LINE = [(-100.0, 40.0), (-99.0, 40.0), (-98.0, 40.0)]   # ~ 106 miles


def test_checkpoints_cover_route_and_miles_sum():
    total = 100.0
    cps = geometry.build_checkpoints(LINE, total, 6000, 25)
    assert cps[0]["mile"] == 0 and cps[-1]["mile"] == total
    assert sum(c["owned_miles"] for c in cps) == pytest.approx(total)
    assert cps[-1]["eta_offset_s"] == pytest.approx(6000)


def test_short_route_single_interval():
    cps = geometry.build_checkpoints(LINE, 8.0, 600, 25)
    assert [c["mile"] for c in cps] == [0, 8.0]
    assert sum(c["owned_miles"] for c in cps) == pytest.approx(8.0)


def test_tiny_stub_merged():
    cps = geometry.build_checkpoints(LINE, 51.0, 3000, 25)
    assert [c["mile"] for c in cps] == [0, 25, 51.0]


def _route(i, levels, dur):
    cps = [{"level": lv, "owned_miles": 10} for lv in levels]
    return {"id": i, "summary": rec.summarize(cps), "duration_s": dur}


def test_fewest_severe_wins_over_speed():
    fast = _route("a", [3, 0, 0], 100)
    slow = _route("b", [2, 2, 2], 999)
    assert rec.recommend([fast, slow])[0] == "b"


def test_high_then_avg_then_time():
    a = _route("a", [2, 0, 0], 500)
    b = _route("b", [1, 1, 1], 900)
    assert rec.recommend([a, b])[0] == "b"          # no high miles
    c = _route("c", [1, 1, 0], 900)
    d = _route("d", [1, 1, 0], 100)
    assert rec.recommend([c, d])[0] == "d"          # tie -> faster


def test_unknown_miles_not_counted_as_low():
    s = rec.summarize([{"level": None, "owned_miles": 10}, {"level": 2, "owned_miles": 10}])
    assert s["unknown_miles"] == 10 and s["avg_risk"] == 2



def test_mileage_attributed_to_ending_checkpoint():
    cps = geometry.build_checkpoints(LINE, 51.0, 3000, 25)
    assert [c["mile"] for c in cps] == [0, 25, 51.0]
    assert [c["owned_miles"] for c in cps] == pytest.approx([0, 25, 26])
    assert sum(c["owned_miles"] for c in cps) == pytest.approx(51.0)


def test_route_with_unknown_miles_is_not_recommendation_eligible():
    incomplete = _route("incomplete", [None, 0, 0], 100)
    complete = _route("complete", [2, 2, 2], 999)

    recommended_id, why = rec.recommend([incomplete, complete])

    assert recommended_id == "complete"
    assert incomplete["recommended"] is False
    assert incomplete["rank"] is None
    assert complete["recommended"] is True
    assert "complete weather coverage" in why[0]


def test_no_recommendation_when_all_routes_have_unknown_weather():
    a = _route("a", [None, 0], 100)
    b = _route("b", [None, 1], 200)

    recommended_id, why = rec.recommend([a, b])

    assert recommended_id is None
    assert all(r["recommended"] is False for r in [a, b])
    assert all(r["rank"] is None for r in [a, b])
    assert "no recommendation" in why[0]
