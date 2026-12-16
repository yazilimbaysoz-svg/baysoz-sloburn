import pytest
from sloburn.policy import parse_policy, PolicyError


def valid_policy():
    return {
        "apiVersion": "sloburn/v1",
        "slo": {
            "name": "api-availability",
            "service": "checkout",
            "objective": 99.9,
            "window_days": 30,
            "sli": "http_success_rate",
            "kind": "availability",
        },
        "alerts": [
            {"long_window": "1h", "short_window": "5m", "burn_rate": 14.4, "severity": "page", "for": "2m"},
            {"long_window": "6h", "short_window": "30m", "burn_rate": 6, "severity": "page", "for": "2m"},
            {"long_window": "3d", "short_window": "6h", "burn_rate": 1, "severity": "ticket", "for": "15m"},
        ],
    }


def test_parse_policy_ok():
    p = parse_policy(valid_policy())
    assert p.slo.name == "api-availability"
    assert p.slo.objective == 99.9
    assert len(p.alerts) == 3
    assert p.alerts[0].burn_rate == 14.4


def test_parse_policy_rejects_bad_version():
    data = valid_policy()
    data["apiVersion"] = "v2"
    with pytest.raises(PolicyError):
        parse_policy(data)


def test_parse_policy_rejects_missing_alerts():
    data = valid_policy()
    data["alerts"] = []
    with pytest.raises(PolicyError):
        parse_policy(data)


def test_parse_policy_rejects_bad_objective_type():
    data = valid_policy()
    data["slo"]["objective"] = "99.9"
    with pytest.raises(PolicyError):
        parse_policy(data)


def test_parse_policy_rejects_non_mapping():
    with pytest.raises(PolicyError):
        parse_policy(["not", "a", "mapping"])
