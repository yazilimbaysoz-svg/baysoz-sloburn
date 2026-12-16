# Plan

## Delivered (v0.1.0)

- [x] Market scan and gap selection (SLO burn-rate policy oracle)
- [x] Strict policy schema (`sloburn/v1`) with YAML/JSON loading
- [x] Deterministic evaluator with SRE workbook-inspired rules
- [x] Adversarial error-rate timeline simulator
- [x] Text/JSON/SARIF 2.1.0 outputs
- [x] CLI: `check`, `simulate`, `explain`
- [x] Tests covering model, policy, evaluator, simulator, CLI, SARIF
- [x] CI workflow (pytest + ruff + semgrep + CLI smoke)
- [x] Docs: market research, architecture, security, changelog, README

## Next

- [ ] OpenSLO import adapter
- [ ] PrometheusRule/alerting-rule export hints (non-authoritative)
- [ ] `--baseline` diff mode for policy regressions
- [ ] Budget exhaustion curve rendering (SVG) for reports
- [ ] Rule waiver file with expiry (policy-as-code hygiene)
- [ ] Additional SLI kinds (latency quantile budget models)
