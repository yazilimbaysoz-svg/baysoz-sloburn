import pytest

from sloburn.policy import PolicyError, parse_policy
from sloburn.simulator import parse_samples


def base_policy():
    return {
        "apiVersion": "sloburn/v1",
        "slo": {
            "name": "api",
            "service": "checkout",
            "objective": 99.9,
            "window_days": 30,
            "sli": "success_rate",
        },
        "alerts": [
            {"long_window": "1h", "short_window": "5m", "burn_rate": 14.4, "severity": "page"},
            {"long_window": "6h", "short_window": "30m", "burn_rate": 6, "severity": "page"},
        ],
    }


def test_for_optional_defaults_to_zero():
    policy = parse_policy(base_policy())
    assert policy.alerts[0].for_duration == "0m"
    assert policy.alerts[0].for_minutes == 0


def test_zero_duration_is_valid():
    data = base_policy()
    data["alerts"][0]["for"] = "0m"
    assert parse_policy(data).alerts[0].for_minutes == 0


def test_non_finite_burn_rate_rejected():
    data = base_policy()
    data["alerts"][0]["burn_rate"] = float("inf")
    with pytest.raises(PolicyError, match="finite"):
        parse_policy(data)


def test_non_finite_objective_rejected():
    data = base_policy()
    data["slo"]["objective"] = float("nan")
    with pytest.raises(PolicyError, match="finite"):
        parse_policy(data)


def test_non_finite_sample_error_rate_rejected():
    with pytest.raises(PolicyError, match="finite"):
        parse_samples([{"minute": 0, "error_rate": float("nan")}])
