# Architecture — baysoz-sloburn

**Baysöz Labs** — baysozlabs@proton.me

## Overview

`baysoz-sloburn` is an offline SLO burn-rate alert policy oracle. It loads a policy (YAML/JSON), evaluates it against deterministic rules derived from the Google SRE Workbook multi-window multi-burn-rate model, and emits text/JSON/SARIF reports. It can also replay an error-rate timeline to prove alert firing behavior.

## Modules

```
src/sloburn/
  __init__.py    # version/identity
  __main__.py    # python -m sloburn
  cli.py         # argparse CLI: check | simulate | explain
  model.py       # domain types, duration parsing
  policy.py      # strict policy loader/validator
  evaluator.py   # deterministic rule engine
  simulator.py   # adversarial timeline replay
  report.py      # text/JSON/SARIF 2.1.0 renderers
```

## Data Flow

```mermaid
flowchart LR
    A[Policy YAML/JSON] --> B[policy.parse_policy]
    B --> C[evaluator.evaluate]
    C --> D[report.render_*]
    D --> E[text / JSON / SARIF]

    A --> F[policy.parse_policy]
    G[Samples JSON/YAML] --> H[simulator.parse_samples]
    F --> I[simulator.simulate]
    H --> I
    I --> J[simulation report]
```

## Rule Model

- `SLO001-SLO004`: SLO structural/objective/budget validity.
- `AL001-AL015`: alert window parsing, severity, burn-rate positivity, window ordering, SRE ratio, budget-consumption math, duplicate detection.
- `COV001-COV005`: coverage (page/ticket presence, fast/slow burn presence).
- `AL010`: informational budget-consumption/exhaustion math per alert.

Severity mapping: rule `error` => SARIF `error`, `warning` => `warning`, `info` => `note`.

Exit codes:
- `0`: pass (no errors; warnings allowed unless `--strict`/`--max-score` fails)
- `1`: policy/evaluation failure or strict/threshold failure
- `2`: usage/input parse error

## Determinism

- No network, no clock, no randomness.
- Stable rule IDs and structured contexts.
- JSON output is deterministic for the same input.
- SARIF includes tool identity, rules, and invocation metadata.

## Security Posture

- No `eval`/`exec`.
- YAML loaded via `yaml.safe_load`.
- Strict type validation before evaluation.
- No secrets, no telemetry.
- Small dependency surface (`PyYAML` only at runtime).

## Extension Points

- New rule IDs in `evaluator.py`.
- Additional output formats in `report.py`.
- Import adapters (OpenSLO/PrometheusRule) can be added as separate modules without changing the core evaluator.
