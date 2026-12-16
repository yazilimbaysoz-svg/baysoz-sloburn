import json
from sloburn.policy import parse_policy
from sloburn.evaluator import evaluate
from sloburn.report import render_sarif, render_json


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
            {"long_window": "1h", "short_window": "5m", "burn_rate": 14.4, "severity": "page", "for": "2m"},
            {"long_window": "6h", "short_window": "30m", "burn_rate": 6, "severity": "page", "for": "2m"},
        ],
    })


def test_sarif_schema_and_tool_metadata():
    result = evaluate(policy())
    sarif = json.loads(render_sarif(policy(), result))
    assert sarif["$schema"] == "https://json.schemastore.org/sarif-2.1.0.json"
    assert sarif["version"] == "2.1.0"
    run = sarif["runs"][0]
    driver = run["tool"]["driver"]
    assert driver["name"] == "baysoz-sloburn"
    assert driver["organization"] == "Baysöz Labs"
    assert driver["properties"]["contact"] == "baysozlabs@proton.me"
    assert run["invocations"][0]["executionSuccessful"] is True


def test_json_report_contains_vendor():
    result = evaluate(policy())
    data = json.loads(render_json(policy(), result))
    assert data["tool"]["vendor"] == "Baysöz Labs"
    assert data["tool"]["email"] == "baysozlabs@proton.me"
    assert data["slo"]["service"] == "checkout"
