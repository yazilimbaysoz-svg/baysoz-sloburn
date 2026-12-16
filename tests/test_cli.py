import json
from pathlib import Path

from sloburn.cli import main


def write_policy(tmp_path: Path) -> Path:
    p = tmp_path / "policy.yaml"
    p.write_text(
        """
apiVersion: sloburn/v1
slo:
  name: api-availability
  service: checkout
  objective: 99.9
  window_days: 30
  sli: http_success_rate
  kind: availability
alerts:
  - long_window: 1h
    short_window: 5m
    burn_rate: 14.4
    severity: page
    for: 2m
  - long_window: 6h
    short_window: 30m
    burn_rate: 6
    severity: page
    for: 2m
  - long_window: 1d
    short_window: 2h
    burn_rate: 3
    severity: ticket
    for: 15m
  - long_window: 3d
    short_window: 6h
    burn_rate: 1
    severity: ticket
    for: 15m
""".strip()
        + "\n",
        encoding="utf-8",
    )
    return p


def write_bad_policy(tmp_path: Path) -> Path:
    p = tmp_path / "bad.yaml"
    p.write_text(
        """
apiVersion: sloburn/v1
slo:
  name: bad
  service: checkout
  objective: 101
  window_days: 30
  sli: http_success_rate
alerts:
  - long_window: 1h
    short_window: 2h
    burn_rate: -1
    severity: page
""".strip()
        + "\n",
        encoding="utf-8",
    )
    return p


def write_samples(tmp_path: Path) -> Path:
    p = tmp_path / "samples.json"
    p.write_text(
        json.dumps(
            [
                {"minute": 0, "error_rate": 0.0},
                {"minute": 1, "error_rate": 0.02},
                {"minute": 5, "error_rate": 0.02},
                {"minute": 10, "error_rate": 0.02},
                {"minute": 30, "error_rate": 0.02},
                {"minute": 60, "error_rate": 0.02},
                {"minute": 90, "error_rate": 0.02},
            ]
        ),
        encoding="utf-8",
    )
    return p


def test_cli_check_pass(tmp_path, capsys):
    policy = write_policy(tmp_path)
    rc = main(["check", str(policy), "--format", "text"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Verdict: PASS" in out
    assert "Baysöz Labs" in out


def test_cli_check_json(tmp_path, capsys):
    policy = write_policy(tmp_path)
    rc = main(["check", str(policy), "--format", "json"])
    assert rc == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["ok"] is True
    assert data["tool"]["vendor"] == "Baysöz Labs"
    assert data["tool"]["email"] == "baysozlabs@proton.me"


def test_cli_check_sarif(tmp_path, capsys):
    policy = write_policy(tmp_path)
    rc = main(["check", str(policy), "--format", "sarif"])
    assert rc == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["version"] == "2.1.0"
    assert data["runs"][0]["tool"]["driver"]["name"] == "baysoz-sloburn"
    assert data["runs"][0]["tool"]["driver"]["organization"] == "Baysöz Labs"


def test_cli_check_fail(tmp_path, capsys):
    policy = write_bad_policy(tmp_path)
    rc = main(["check", str(policy)])
    assert rc == 1
    out = capsys.readouterr().out
    assert "FAIL" in out


def test_cli_simulate(tmp_path, capsys):
    policy = write_policy(tmp_path)
    samples = write_samples(tmp_path)
    rc = main(["simulate", str(policy), "--samples", str(samples), "--format", "text"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Firings:" in out
    assert "severity=page" in out


def test_cli_simulate_json(tmp_path, capsys):
    policy = write_policy(tmp_path)
    samples = write_samples(tmp_path)
    rc = main(["simulate", str(policy), "--samples", str(samples), "--format", "json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["tool"]["vendor"] == "Baysöz Labs"
    assert len(data["simulation"]["firings"]) >= 1


def test_cli_explain(tmp_path, capsys):
    policy = write_policy(tmp_path)
    rc = main(["explain", str(policy)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Baysöz Labs" in out
    assert "burn_rate=14.4x" in out


def test_cli_strict_fails_on_warnings(tmp_path, capsys):
    # policy with only 1 alert triggers coverage warnings
    p = tmp_path / "one.yaml"
    p.write_text(
        """
apiVersion: sloburn/v1
slo:
  name: api
  service: checkout
  objective: 99.9
  window_days: 30
  sli: http_success_rate
alerts:
  - long_window: 1h
    short_window: 5m
    burn_rate: 14.4
    severity: page
""".strip()
        + "\n",
        encoding="utf-8",
    )
    rc = main(["check", str(p), "--strict"])
    assert rc == 1
