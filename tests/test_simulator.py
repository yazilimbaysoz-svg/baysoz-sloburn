from sloburn.policy import parse_policy
from sloburn.simulator import parse_samples, simulate


def policy():
    return parse_policy({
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
            {"long_window": "1h", "short_window": "5m", "burn_rate": 14.4, "severity": "page", "for": "0m"},
            {"long_window": "6h", "short_window": "30m", "burn_rate": 6, "severity": "page", "for": "0m"},
            {"long_window": "1d", "short_window": "2h", "burn_rate": 3, "severity": "ticket", "for": "0m"},
        ],
    })


def test_simulation_fires_on_high_burn():
    # 30d SLO 99.9% => budget 0.001. burn rate 14.4 means error_rate >= 0.0144
    samples = parse_samples([
        {"minute": 0, "error_rate": 0.0},
        {"minute": 1, "error_rate": 0.02},
        {"minute": 5, "error_rate": 0.02},
        {"minute": 10, "error_rate": 0.02},
        {"minute": 30, "error_rate": 0.02},
        {"minute": 60, "error_rate": 0.02},
        {"minute": 90, "error_rate": 0.02},
    ])
    sim = simulate(policy(), samples)
    assert sim.max_observed_burn_rate > 10
    assert len(sim.firings) >= 1
    assert sim.firings[0].severity == "page"


def test_simulation_no_fire_on_healthy():
    samples = parse_samples([
        {"minute": 0, "error_rate": 0.0},
        {"minute": 10, "error_rate": 0.0001},
        {"minute": 30, "error_rate": 0.0001},
        {"minute": 60, "error_rate": 0.0002},
    ])
    sim = simulate(policy(), samples)
    assert len(sim.firings) == 0


def test_parse_samples_rejects_bad_rate():
    try:
        parse_samples([{"minute": 0, "error_rate": 2.0}])
    except Exception as e:
        assert "between 0 and 1" in str(e)
    else:
        raise AssertionError("expected error")


def test_parse_samples_rejects_duplicate_minute():
    try:
        parse_samples([{"minute": 0, "error_rate": 0.0}, {"minute": 0, "error_rate": 0.1}])
    except Exception as e:
        assert "duplicate" in str(e)
    else:
        raise AssertionError("expected error")
