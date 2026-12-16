"""CLI for baysoz-sloburn.

Built by Baysöz Labs <baysozlabs@proton.me>.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml

from . import __version__, __author__, __email__
from .evaluator import evaluate
from .policy import PolicyError, parse_policy
from .report import (
    render_json,
    render_sarif,
    render_simulation_json,
    render_simulation_text,
    render_text,
)
from .simulator import parse_samples, simulate


def _load_yaml_or_json(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    # Try JSON first for .json, else YAML (which also parses JSON)
    if path.suffix.lower() == ".json":
        return json.loads(text)
    return yaml.safe_load(text)


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sloburn",
        description=(
            "baysoz-sloburn: Offline SLO burn-rate alert policy oracle with deterministic "
            "text, JSON, and SARIF 2.1.0 CI gates. Built by Baysöz Labs <baysozlabs@proton.me>."
        ),
    )
    p.add_argument("--version", action="version", version=f"sloburn {__version__} (Baysöz Labs <{__email__}>)")

    sub = p.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Validate an SLO burn-rate policy and emit findings.")
    check.add_argument("policy", help="Path to SLO policy YAML/JSON file")
    check.add_argument("--format", choices=["text", "json", "sarif"], default="text", help="Output format")
    check.add_argument("--output", "-o", help="Write output to file instead of stdout")
    check.add_argument("--strict", action="store_true", help="Exit non-zero on warnings as well as errors")
    check.add_argument("--max-score", type=int, default=None, help="Fail if score is below this threshold (0-100)")

    sim = sub.add_parser("simulate", help="Replay an error-rate timeline against a policy and report alert firings.")
    sim.add_argument("policy", help="Path to SLO policy YAML/JSON file")
    sim.add_argument("--samples", required=True, help="Path to samples JSON/YAML file (list of {minute, error_rate})")
    sim.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    sim.add_argument("--output", "-o", help="Write output to file instead of stdout")
    sim.add_argument("--expect-fire", action="store_true", help="Exit non-zero if no alerts fire")

    explain = sub.add_parser("explain", help="Show the SRE burn-rate math for a policy without lint findings.")
    explain.add_argument("policy", help="Path to SLO policy YAML/JSON file")
    explain.add_argument("--format", choices=["text", "json"], default="text")

    return p


def _emit(text: str, output: str | None) -> None:
    if output:
        Path(output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def _cmd_check(args: argparse.Namespace) -> int:
    try:
        raw = _load_yaml_or_json(Path(args.policy))
        policy = parse_policy(raw)
    except (OSError, json.JSONDecodeError, yaml.YAMLError, PolicyError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2

    result = evaluate(policy)
    if args.format == "json":
        out = render_json(policy, result)
    elif args.format == "sarif":
        out = render_sarif(policy, result)
    else:
        out = render_text(policy, result)
    _emit(out, args.output)

    if result.errors:
        return 1
    if args.strict and result.warnings:
        return 1
    if args.max_score is not None and result.score < args.max_score:
        return 1
    return 0


def _cmd_simulate(args: argparse.Namespace) -> int:
    try:
        policy_raw = _load_yaml_or_json(Path(args.policy))
        policy = parse_policy(policy_raw)
        samples_raw = _load_yaml_or_json(Path(args.samples))
        samples = parse_samples(samples_raw)
        sim = simulate(policy, samples)
    except (OSError, json.JSONDecodeError, yaml.YAMLError, PolicyError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2

    if args.format == "json":
        out = render_simulation_json(sim)
    else:
        out = render_simulation_text(sim)
    _emit(out, args.output)

    if args.expect_fire and not sim.firings:
        return 1
    return 0


def _cmd_explain(args: argparse.Namespace) -> int:
    try:
        raw = _load_yaml_or_json(Path(args.policy))
        policy = parse_policy(raw)
    except (OSError, json.JSONDecodeError, yaml.YAMLError, PolicyError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2

    slo = policy.slo
    budget = slo.error_budget
    rows: list[dict[str, Any]] = []
    for idx, a in enumerate(policy.alerts):
        try:
            long_m = a.long_minutes
        except ValueError:
            long_m = -1
        budget_consumed_pct = ((long_m / slo.window_minutes) * a.burn_rate * 100.0) if long_m > 0 else None
        exhaustion_minutes = (slo.window_minutes / a.burn_rate) if a.burn_rate > 0 else None
        rows.append({
            "index": idx,
            "severity": a.severity,
            "burn_rate": a.burn_rate,
            "long_window": a.long_window,
            "short_window": a.short_window,
            "for": a.for_duration,
            "budget_consumed_pct_in_long_window": round(budget_consumed_pct, 6) if budget_consumed_pct is not None else None,
            "budget_exhaustion_time": f"{int(exhaustion_minutes)}m" if exhaustion_minutes is not None else None,
        })

    if args.format == "json":
        payload = {
            "tool": {"name": "baysoz-sloburn", "version": __version__, "vendor": __author__, "email": __email__},
            "slo": {
                "name": slo.name, "service": slo.service, "objective": slo.objective,
                "window_days": slo.window_days, "error_budget_fraction": round(budget, 10),
            },
            "alerts": rows,
        }
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    else:
        lines = []
        lines.append(f"sloburn explain — {__author__} <{__email__}>")
        lines.append(f"SLO: {slo.service}/{slo.name} objective={slo.objective}% window={slo.window_days}d")
        lines.append(f"Error budget: {budget * 100:.6f}% ({budget:.10f})")
        lines.append("")
        for r in rows:
            lines.append(
                f"[{r['index']}] severity={r['severity']} burn_rate={r['burn_rate']}x "
                f"long={r['long_window']} short={r['short_window']} for={r['for']} "
                f"budget_in_long={r['budget_consumed_pct_in_long_window']}% "
                f"exhaustion={r['budget_exhaustion_time']}"
            )
        sys.stdout.write("\n".join(lines) + "\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "check":
        return _cmd_check(args)
    if args.command == "simulate":
        return _cmd_simulate(args)
    if args.command == "explain":
        return _cmd_explain(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
