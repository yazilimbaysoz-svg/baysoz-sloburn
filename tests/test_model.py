from sloburn.model import parse_duration_minutes, format_duration, SLOSpec


def test_parse_duration_minutes():
    assert parse_duration_minutes("5m") == 5
    assert parse_duration_minutes("1h") == 60
    assert parse_duration_minutes("2d") == 2880
    assert parse_duration_minutes("30m") == 30


def test_parse_duration_invalid():
    for bad in ["", "m", "5", "-1m", "5x", "1.5h", None]:
        try:
            parse_duration_minutes(bad)  # type: ignore[arg-type]
        except (ValueError, TypeError):
            pass
        else:
            raise AssertionError(f"expected failure for {bad!r}")


def test_format_duration():
    assert format_duration(5) == "5m"
    assert format_duration(60) == "1h"
    assert format_duration(1440) == "1d"
    assert format_duration(90) == "90m"


def test_slo_error_budget():
    slo = SLOSpec(name="api", service="svc", objective=99.9, window_days=30, sli="availability")
    assert abs(slo.error_budget - 0.001) < 1e-12
    assert slo.window_minutes == 43200
