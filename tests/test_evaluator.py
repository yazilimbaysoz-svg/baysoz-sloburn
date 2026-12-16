from sloburn.policy import parse_policy
from sloburn.evaluator import evaluate


def base_policy():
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
            {"long_window": "1d", "short_window": "2h", "burn_rate": 3, "severity": "ticket", "for": "15m"},
            {"long_window": "3d", "short_window": "6h", "burn_rate": 1, "severity": "ticket", "for": "15m"},
        ],
    }


def test_good_policy_passes():
    result = evaluate(parse_policy(base_policy()))
    assert result.ok
    assert result.score >= 80
    assert not result.errors


def test_bad_objective_fails():
    p = base_policy()
    p["slo"]["objective"] = 101
    result = evaluate(parse_policy(p))
    assert not result.ok
    assert any(f.rule_id == "SLO001" for f in result.errors)


def test_short_window_exceeds_long_window():
    p = base_policy()
    p["alerts"][0]["short_window"] = "2h"
    p["alerts"][0]["long_window"] = "1h"
    result = evaluate(parse_policy(p))
    assert not result.ok
    assert any(f.rule_id == "AL006" for f in result.errors)


def test_duplicate_alert_detected():
    p = base_policy()
    p["alerts"].append(dict(p["alerts"][0]))
    result = evaluate(parse_policy(p))
    assert not result.ok
    assert any(f.rule_id == "AL015" for f in result.errors)


def test_missing_page_coverage_warns():
    p = base_policy()
    p["alerts"] = [
        {"long_window": "1d", "short_window": "2h", "burn_rate": 1, "severity": "ticket", "for": "15m"},
        {"long_window": "3d", "short_window": "6h", "burn_rate": 0.5, "severity": "ticket", "for": "15m"},
    ]
    result = evaluate(parse_policy(p))
    assert result.ok  # warnings only
    assert any(f.rule_id == "COV001" for f in result.warnings)


def test_negative_burn_rate_fails():
    p = base_policy()
    p["alerts"][0]["burn_rate"] = -1
    result = evaluate(parse_policy(p))
    assert not result.ok
    assert any(f.rule_id == "AL005" for f in result.errors)


def test_info_budget_math_present():
    result = evaluate(parse_policy(base_policy()))
    assert any(f.rule_id == "AL010" for f in result.findings)


def test_window_exceeds_slo_window():
    p = base_policy()
    p["alerts"][0]["long_window"] = "60d"
    result = evaluate(parse_policy(p))
    assert not result.ok
    assert any(f.rule_id == "AL008" for f in result.errors)
