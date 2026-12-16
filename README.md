# baysoz-sloburn

[![CI](https://github.com/yazilimbaysoz-svg/baysoz-sloburn/actions/workflows/ci.yml/badge.svg)](https://github.com/yazilimbaysoz-svg/baysoz-sloburn/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.13%2B-3776AB)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![SARIF](https://img.shields.io/badge/SARIF-2.1.0-blue)](https://sarifweb.azurewebsites.net/)

**Offline SLO burn-rate alert policy oracle with deterministic text, JSON, and SARIF 2.1.0 CI gates.**

Built by **Baysöz Labs** — [baysozlabs@proton.me](mailto:baysozlabs@proton.me) — <https://github.com/yazilimbaysoz-svg>

`baysoz-sloburn` validates multi-window, multi-burn-rate SLO alert policies before they reach production. It catches math mistakes, missing coverage, bad window ratios, and duplicate alerts — then proves behavior by replaying adversarial error-rate timelines. No Prometheus, no cluster, no LLM, no network.

## Why

Burn-rate alerting (Google SRE Workbook) is powerful but easy to misconfigure: wrong burn rates for an objective, short/long window mismatches, no slow-burn ticket coverage, or thresholds that silently never page. `sloburn` makes those mistakes deterministic CI failures.

See [docs/MARKET_RESEARCH.md](docs/MARKET_RESEARCH.md) for ecosystem analysis.

## Features

- **Policy lint + math oracle**: validates SLO objective/window/budget and alert burn-rate semantics.
- **SRE workbook checks**: window ratio sanity, fast/slow burn coverage, page/ticket coverage.
- **Adversarial replay**: simulate an incident error-rate timeline and see which alerts fire, when, and how much budget was consumed.
- **CI-native outputs**: human text, machine JSON, and SARIF 2.1.0.
- **Deterministic**: same input => same output, stable rule IDs.
- **Offline & safe**: no network, no eval, `yaml.safe_load` only, minimal deps.

## Install

```bash
# with uv (recommended)
uv venv
uv pip install -e .

# or pip
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

Requires Python 3.13+.

## Quick Start

Create a policy:

```yaml
# policy.yaml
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
```

Validate it:

```bash
sloburn check policy.yaml
```

Replay an incident:

```bash
sloburn simulate policy.yaml --samples examples/incident-spike.json
```

Explain burn math:

```bash
sloburn explain policy.yaml
```

## Real CLI Output

### `sloburn --version`

```text
sloburn 0.1.0 (Baysöz Labs <baysozlabs@proton.me>)
```

### `sloburn --help`

```text
usage: sloburn [-h] [--version] {check,simulate,explain} ...

baysoz-sloburn: Offline SLO burn-rate alert policy oracle with deterministic
text, JSON, and SARIF 2.1.0 CI gates. Built by Baysöz Labs
<baysozlabs@proton.me>.

positional arguments:
  {check,simulate,explain}
    check               Validate an SLO burn-rate policy and emit findings.
    simulate            Replay an error-rate timeline against a policy and
                        report alert firings.
    explain             Show the SRE burn-rate math for a policy without lint
                        findings.

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
```

### `sloburn check examples/checkout-api.yaml`

```text
baysoz-sloburn v0.1.0 — Baysöz Labs <baysozlabs@proton.me>
SLO: checkout/api-availability  objective=99.9%  window=30d  kind=availability
Error budget: 0.100000% (0.00100000 fraction)
Alerts: 4  Score: 95/100  Verdict: PASS

Findings:
  - [INFO] AL010 [alerts[0]]: Alert would consume 2.0000% of error budget if sustained for 1h at 14.4x burn; budget exhausts in 50h at this rate
  - [INFO] AL010 [alerts[1]]: Alert would consume 5.0000% of error budget if sustained for 6h at 6.0x burn; budget exhausts in 5d at this rate
  - [WARNING] AL011 [alerts[1]]: Page alert consumes 5.0000% of budget in 6h (recommended <= 2.0% for fast-burn page)
  - [INFO] AL010 [alerts[2]]: Alert would consume 10.0000% of error budget if sustained for 1d at 3.0x burn; budget exhausts in 10d at this rate
  - [INFO] AL010 [alerts[3]]: Alert would consume 10.0000% of error budget if sustained for 3d at 1.0x burn; budget exhausts in 30d at this rate

Summary:
  error_count: 0
  warning_count: 1
  info_count: 4
  page_alerts: 2
  ticket_alerts: 2
```

### `sloburn simulate examples/checkout-api.yaml --samples examples/incident-spike.json`

```text
baysoz-sloburn v0.1.0 simulation — Baysöz Labs <baysozlabs@proton.me>
SLO: api-availability  objective=99.9%  window=30d
Samples: 10  Max observed burn rate: 30.0000x
Total budget consumed (observed span): 4.930556%

Firings:
  - alert[1] severity=page threshold=6.0x fired_at=10m long=7.0000x short=7.0000x budget_at_fire=0.0116%
  - alert[2] severity=ticket threshold=3.0x fired_at=10m long=7.0000x short=7.0000x budget_at_fire=0.0116%
  - alert[3] severity=ticket threshold=1.0x fired_at=10m long=7.0000x short=7.0000x budget_at_fire=0.0116%
  - alert[0] severity=page threshold=14.4x fired_at=20m long=16.2000x short=30.0000x budget_at_fire=0.5903%
```

## CLI

```text
sloburn check <policy.yaml|json> [--format text|json|sarif] [--output FILE] [--strict] [--max-score N]
sloburn simulate <policy.yaml|json> --samples <samples.json|yaml> [--format text|json] [--output FILE] [--expect-fire]
sloburn explain <policy.yaml|json> [--format text|json]
```

Exit codes:
- `0` success
- `1` check/simulation failure
- `2` invalid input / usage

## Policy Schema

```yaml
apiVersion: sloburn/v1
slo:
  name: string
  service: string
  objective: 99.9        # percent, 0 < x < 100
  window_days: 30        # 1..365
  sli: string
  kind: availability | latency | error_rate
alerts:
  - long_window: 1h      # duration: Nm/Nh/Nd
    short_window: 5m
    burn_rate: 14.4      # positive number
    severity: page|ticket
    for: 2m              # optional
```

## Rule IDs

| Rule | Severity | Meaning |
|---|---|---|
| SLO001-004 | error | SLO objective/window/kind/budget validity |
| AL001-005 | error | Alert field parsing and value validity |
| AL006 | error | Short window exceeds long window |
| AL007 | warning | Short/long ratio outside recommended range |
| AL008 | error | Alert window exceeds SLO window |
| AL009 | warning | `for` exceeds long window |
| AL010 | info | Budget consumption/exhaustion math |
| AL011-014 | warning | Budget/threshold sanity for page/ticket |
| AL015 | error | Duplicate alert window |
| COV001-005 | warning | Missing page/ticket/fast/slow coverage |

## SARIF for CI

```bash
sloburn check policy.yaml --format sarif --output sloburn.sarif
```

Upload `sloburn.sarif` with GitHub Code Scanning or any SARIF 2.1.0 consumer.

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Security

See [SECURITY.md](SECURITY.md). Report issues to **baysozlabs@proton.me**.

## Development

```bash
uv venv
uv pip install -e ".[dev]"
uv run pytest -q
uv run ruff check --select E,F,W,S,B .
uv run --with semgrep semgrep --config p/default --error .
```

## License

MIT — Copyright (c) 2026 Baysöz Labs <baysozlabs@proton.me>

Built by **Baysöz Labs**.
