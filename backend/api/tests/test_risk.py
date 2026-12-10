import pytest
from api.risk import Level, wind_level, rain_level, snow_level, assess

L, M, H, S, N = Level.LOW, Level.MODERATE, Level.HIGH, Level.SEVERE, Level.NO_TRAVEL


@pytest.mark.parametrize("v,exp", [(0, L), (24.9, L), (25, M), (34.9, M), (35, H), (44.9, H),
                                   (45, S), (54.9, S), (55, N), (80, N)])
def test_wind(v, exp): assert wind_level(v) == exp


@pytest.mark.parametrize("v,exp", [(0, L), (0.099, L), (0.10, M), (0.249, M), (0.25, H), (0.499, H),
                                   (0.50, S), (1.00, S), (1.001, N)])
def test_rain(v, exp): assert rain_level(v) == exp


@pytest.mark.parametrize("v,exp", [(0, L), (0.49, L), (0.5, M), (0.99, M), (1.0, H), (1.99, H),
                                   (2.0, S), (3.0, S), (3.01, N)])
def test_snow(v, exp): assert snow_level(v) == exp


def test_max_of_conditions():
    assert assess(10, 0.3, 0.6, 10_000).level == H


def test_wind55_no_travel_any_load():
    assert assess(55, 0, 0, 0).level == N


def test_wind45_heavy_no_travel():
    assert assess(50, 0, 0, 30_001).level == N


def test_wind45_at_30000_is_severe_only():
    assert assess(50, 0, 0, 30_000).level == S


def test_wind35_heavy_severe():
    assert assess(40, 0, 0, 40_001).level == S


def test_wind35_at_40000_stays_high():
    assert assess(40, 0, 0, 40_000).level == H


def test_load_rules_never_downgrade():
    assert assess(40, 0.9, 0, 50_000).level == S      # rain severe, wind rule severe
    assert assess(40, 1.5, 0, 50_000).level == N      # rain no-travel not lowered
