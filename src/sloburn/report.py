"""Report renderers: text, JSON, SARIF 2.1.0.

Built by Baysöz Labs <baysozlabs@proton.me>.
"""

from __future__ import annotations

import json
from typing import Any

from . import __version__
from .evaluator import EvaluationResult
from .policy import SLOPolicy
from .simulator import SimulationResult

TOOL_NAME = "baysoz-sloburn"
TOOL_VENDOR = "Baysöz Labs"
TOOL_EMAIL = "baysozlabs@proton.me"
TOOL_INFO_URI = "https://github.com/yazilimbaysoz-svg/baysoz-sloburn"
SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"


def render_text(policy: SLOPolicy, result: EvaluationResult) -> str:
    slo = policy.slo
    lines: list[str] = []
    lines.append(f"{TOOL_NAME} v{__version__} — {TOOL_VENDOR} <{TOOL_EMAIL}>")
    lines.append(f"SLO: {slo.service}/{slo.name}  objective={slo.objective}%  window={slo.window_days}d  kind={slo.kind}")
    lines.append(f"Error budget: {slo.error_budget * 100:.6f}% ({slo.error_budget:.8f} fraction)")
    lines.append(f"Alerts: {len(policy.alerts)}  Score: {result.score}/100  Verdict: {'PASS' if result.ok else 'FAIL'}")
    lines.append("")
    if not result.findings:
        lines.append("No findings.")
    else:
        lines.append("Findings:")
        for f in result.findings:
            loc = f" [{f.field}]" if f.field else ""
            lines.append(f"  - [{f.severity.upper()}] {f.rule_id}{loc}: {f.message}")
    lines.append("")
    lines.append("Summary:")
    for k in ("error_count", "warning_count", "info_count", "page_alerts", "ticket_alerts"):
        lines.append(f"  {k}: {result.stats.get(k)}")
    return "\n".join(lines)


def render_json(policy: SLOPolicy, result: EvaluationResult) -> str:
    payload: dict[str, Any] = {
        "tool": {
            "name": TOOL_NAME,
            "version": __version__,
            "vendor": TOOL_VENDOR,
            "email": TOOL_EMAIL,
            "info_uri": TOOL_INFO_URI,
        },
        "slo": {
            "name": policy.slo.name,
            "service": policy.slo.service,
            "objective": policy.slo.objective,
            "window_days": policy.slo.window_days,
            "kind": policy.slo.kind,
            "sli": policy.slo.sli,
            "error_budget_fraction": round(policy.slo.error_budget, 10) if 0 < policy.slo.objective < 100 else None,
            "labels": policy.slo.labels,
            "annotations": policy.slo.annotations,
        },
        "alerts": [
            {
                "long_window": a.long_window,
                "short_window": a.short_window,
                "burn_rate": a.burn_rate,
                "severity": a.severity,
                "for": a.for_duration,
            }
            for a in policy.alerts
        ],
        "ok": result.ok,
        "score": result.score,
        "stats": result.stats,
        "findings": [f.to_dict() for f in result.findings],
    }
    return json.dumps(payload, indent=2, sort_keys=False) + "\n"


def _sarif_level(severity: str) -> str:
    if severity == "error":
        return "error"
    if severity == "warning":
        return "warning"
    return "note"


def render_sarif(policy: SLOPolicy, result: EvaluationResult) -> str:
    rules_seen: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []
    for f in result.findings:
        if f.rule_id not in rules_seen:
            rules_seen[f.rule_id] = {
                "id": f.rule_id,
                "name": f.rule_id,
                "shortDescription": {"text": f.rule_id},
                "fullDescription": {"text": f.message},
                "defaultConfiguration": {"level": _sarif_level(f.severity)},
                "properties": {"precision": "high", "tags": ["slo", "burn-rate", "reliability"]},
            }
        msg = f.message
        if f.field:
            msg = f"{msg} (field: {f.field})"
        results.append({
            "ruleId": f.rule_id,
            "level": _sarif_level(f.severity),
            "message": {"text": msg},
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": f"slo://{policy.slo.service}/{policy.slo.name}"},
                    },
                    "logicalLocations": [
                        {"name": f.field or "policy", "kind": "object"}
                    ],
                }
            ],
            "properties": f.context,
        })

    sarif = {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": TOOL_NAME,
                        "version": __version__,
                        "informationUri": TOOL_INFO_URI,
                        "organization": TOOL_VENDOR,
                        "rules": list(rules_seen.values()),
                        "properties": {"contact": TOOL_EMAIL},
                    }
                },
                "invocations": [
                    {
                        "executionSuccessful": True,
                        "properties": {
                            "vendor": TOOL_VENDOR,
                            "contact": TOOL_EMAIL,
                            "score": result.score,
                            "verdict": "PASS" if result.ok else "FAIL",
                        },
                    }
                ],
                "results": results,
            }
        ],
    }
    return json.dumps(sarif, indent=2, sort_keys=False) + "\n"


def render_simulation_text(sim: SimulationResult) -> str:
    lines: list[str] = []
    lines.append(f"{TOOL_NAME} v{__version__} simulation — {TOOL_VENDOR} <{TOOL_EMAIL}>")
    lines.append(f"SLO: {sim.slo_name}  objective={sim.objective}%  window={sim.window_days}d")
    lines.append(f"Samples: {sim.samples}  Max observed burn rate: {sim.max_observed_burn_rate:.4f}x")
    lines.append(f"Total budget consumed (observed span): {sim.total_budget_consumed_pct:.6f}%")
    lines.append("")
    if not sim.firings:
        lines.append("No alerts fired.")
    else:
        lines.append("Firings:")
        for f in sim.firings:
            lines.append(
                f"  - alert[{f.alert_index}] severity={f.severity} threshold={f.burn_rate_threshold}x "
                f"fired_at={f.fired_at_minute}m long={f.observed_burn_rate_long:.4f}x short={f.observed_burn_rate_short:.4f}x "
                f"budget_at_fire={f.budget_consumed_pct_at_fire:.4f}%"
            )
    return "\n".join(lines)


def render_simulation_json(sim: SimulationResult) -> str:
    payload = {
        "tool": {
            "name": TOOL_NAME,
            "version": __version__,
            "vendor": TOOL_VENDOR,
            "email": TOOL_EMAIL,
        },
        "simulation": sim.to_dict(),
    }
    return json.dumps(payload, indent=2, sort_keys=False) + "\n"
