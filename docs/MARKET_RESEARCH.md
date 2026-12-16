# Market Research — baysoz-sloburn

**Baysöz Labs** — baysozlabs@proton.me — https://github.com

## Problem

SLO burn-rate alerting is the recommended SRE practice for turning error budgets into actionable alerts (Google SRE Workbook, "Alerting on SLOs"). In practice, teams routinely ship broken burn-rate policies:

- **Wrong window ratios**: short/long windows not paired correctly, causing alerts that never fire or flap.
- **Math errors**: burn-rate thresholds that don't match the declared SLO objective/window, silently over- or under-alerting.
- **Coverage gaps**: only fast-burn pages or only slow-burn tickets, leaving either budget exhaustion or slow leaks undetected.
- **Copy-paste drift**: Prometheus/alerting rules copied across services without recalculating for different objectives (99.9% vs 99.99%) or windows.
- **No CI gate**: policy changes reviewed by eye; no deterministic pass/fail signal in pull requests.
- **No incident replay**: teams cannot prove an alert would have fired for a known incident timeline before deploying.

## Ecosystem Scan (2026)

Searched live GitHub ecosystem for SLO/burn-rate tooling (2026-12-16):

- `openslo/oslo` and OpenSLO specs define structure but do not provide a local adversarial burn simulator or SARIF CI gate for alert math.
- `slok/sloth` generates Prometheus rules from SLO specs (Go) but focuses on generation, not on auditing arbitrary policies for mathematical correctness, coverage, and CI enforcement as a standalone offline oracle.
- `google/slo-generator` is heavier, service-integrated, and oriented around generating configs from data sources rather than offline deterministic policy verification.
- `prometheus/prometheus` has rule linting (`promtool`) but no SLO/burn-rate semantic model.
- Pyrra (Go) provides UI/controller workflows; not a lightweight offline CI oracle with adversarial replay.

Gap: a **small, offline, deterministic CLI** that (1) validates burn-rate alert policy math against SRE workbook rules, (2) emits SARIF 2.1.0 for CI code scanning, (3) replays adversarial error-rate timelines to prove alert firing behavior, and (4) runs with zero services, zero LLMs, zero network.

## Target Users

- SRE/Platform teams reviewing SLO alert PRs.
- Service owners migrating to error-budget alerting.
- CI pipelines enforcing reliability policy quality gates.
- Incident reviewers replaying timelines against declared policies.

## Differentiation

| Capability | baysoz-sloburn | promtool | sloth | Pyrra |
|---|---:|---:|---:|---:|
| Offline, no cluster | yes | yes | yes | no (controller/UI) |
| Burn-rate math validation | yes | no | partial (generation) | partial |
| SRE workbook window-ratio checks | yes | no | no | no |
| Adversarial timeline replay | yes | no | no | no |
| SARIF 2.1.0 output | yes | no | no | no |
| Deterministic score & exit codes | yes | partial | no | no |
| Zero heavy deps | yes | n/a | Go binary | Go + UI |

## 2026-2027 Relevance

As organizations adopt OpenSLO and multi-window burn-rate alerting at scale, policy correctness becomes a supply-chain-like reliability concern: a bad alert policy is a silent production risk. CI-native, offline, auditable policy oracles fit platform-engineering golden paths and regulated environments where external services/LLMs are not allowed in the validation path.

## Risk & Scope

- Does not query Prometheus or any TSDB (by design).
- Does not generate PrometheusRule CRDs (complementary to sloth).
- Focuses on policy correctness, coverage, and replay evidence.
- Deterministic: same input => same output.
