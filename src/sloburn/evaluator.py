"""Deterministic SLO burn-rate policy evaluator.

Rules are based on the Google SRE Workbook multi-window, multi-burn-rate
alerting model plus operational safety checks. Every finding is explainable
and includes machine-readable context.

Built by Baysöz Labs <baysozlabs@proton.me>.
"""

from __future__ import annotations

from dataclasses import dataclass

from .model import Finding, format_duration
from .policy import SLOPolicy

# Google SRE workbook recommended max budget consumption per window class.
# (long_window_fraction_of_slo, max_budget_consumed_fraction)
RECOMMENDED_PAGE_MAX_BUDGET = 0.02  # 2% for fast-burn page
RECOMMENDED_TICKET_MAX_BUDGET = 0.10  # 10% for slow-burn ticket

KIND_ALLOWED = {"availability", "latency", "error_rate"}


@dataclass(frozen=True)
class EvaluationResult:
    ok: bool
    findings: tuple[Finding, ...]
    score: int  # 0-100, deterministic quality score
    stats: dict[str, object]

    @property
    def errors(self) -> tuple[Finding, ...]:
        return tuple(f for f in self.findings if f.severity == "error")

    @property
    def warnings(self) -> tuple[Finding, ...]:
        return tuple(f for f in self.findings if f.severity == "warning")


def _budget_consumed_fraction(alert_long_minutes: int, burn_rate: float, slo_window_minutes: int) -> float:
    """Fraction of the total error budget consumed if burn_rate sustains for long window."""
    return (alert_long_minutes / slo_window_minutes) * burn_rate


def evaluate(policy: SLOPolicy) -> EvaluationResult:
    findings: list[Finding] = []
    slo = policy.slo
    alerts = policy.alerts

    # --- SLO-level checks ---
    if not (0.0 < slo.objective < 100.0):
        findings.append(Finding(
            "SLO001", "error",
            f"SLO objective must be between 0 and 100 (exclusive); got {slo.objective}",
            field="slo.objective",
            context={"objective": slo.objective},
        ))
    if slo.window_days < 1 or slo.window_days > 365:
        findings.append(Finding(
            "SLO002", "error",
            f"SLO window_days must be between 1 and 365; got {slo.window_days}",
            field="slo.window_days",
            context={"window_days": slo.window_days},
        ))
    if slo.kind not in KIND_ALLOWED:
        findings.append(Finding(
            "SLO003", "error",
            f"SLO kind must be one of {sorted(KIND_ALLOWED)}; got {slo.kind!r}",
            field="slo.kind",
            context={"kind": slo.kind, "allowed": sorted(KIND_ALLOWED)},
        ))
    if slo.objective >= 100.0 or slo.objective <= 0.0:
        # already reported; avoid division weirdness below
        budget = 0.0
    else:
        budget = slo.error_budget

    if budget <= 0 and 0 < slo.objective < 100.0:
        findings.append(Finding(
            "SLO004", "error",
            "Computed error budget is zero; objective is effectively 100%",
            field="slo.objective",
            context={"objective": slo.objective},
        ))

    # --- alert-level checks ---
    seen_pairs: set[tuple[str, str, float, str]] = set()
    page_count = 0
    ticket_count = 0

    for idx, a in enumerate(alerts):
        ctx_prefix = f"alerts[{idx}]"
        # parse/validate durations
        try:
            long_m = a.long_minutes
        except ValueError as exc:
            findings.append(Finding("AL001", "error", str(exc), field=f"{ctx_prefix}.long_window"))
            continue
        try:
            short_m = a.short_minutes
        except ValueError as exc:
            findings.append(Finding("AL002", "error", str(exc), field=f"{ctx_prefix}.short_window"))
            continue
        try:
            for_m = a.for_minutes
        except ValueError as exc:
            findings.append(Finding("AL003", "error", str(exc), field=f"{ctx_prefix}.for"))
            continue

        if a.severity not in ("page", "ticket"):
            findings.append(Finding(
                "AL004", "error",
                f"severity must be 'page' or 'ticket'; got {a.severity!r}",
                field=f"{ctx_prefix}.severity",
                context={"severity": a.severity},
            ))
        else:
            if a.severity == "page":
                page_count += 1
            else:
                ticket_count += 1

        if a.burn_rate <= 0:
            findings.append(Finding(
                "AL005", "error",
                f"burn_rate must be > 0; got {a.burn_rate}",
                field=f"{ctx_prefix}.burn_rate",
                context={"burn_rate": a.burn_rate},
            ))
            continue

        # Window relationship
        if short_m > long_m:
            findings.append(Finding(
                "AL006", "error",
                f"short_window ({a.short_window}) must not exceed long_window ({a.long_window})",
                field=f"{ctx_prefix}.short_window",
                context={"short_window": a.short_window, "long_window": a.long_window},
            ))

        # SRE workbook: short window should be ~1/12 of long window (allow 1/3 to 1/20)
        if long_m > 0:
            ratio = short_m / long_m
            if ratio > 1.0:
                pass  # already AL006
            elif ratio < (1 / 20) or ratio > (1 / 3):
                findings.append(Finding(
                    "AL007", "warning",
                    (
                        f"short_window/long_window ratio {ratio:.3f} is outside recommended "
                        f"range [0.05, 0.333] (SRE workbook suggests ~1/12)"
                    ),
                    field=f"{ctx_prefix}.short_window",
                    context={
                        "short_window": a.short_window,
                        "long_window": a.long_window,
                        "ratio": round(ratio, 4),
                        "recommended_ratio": round(1 / 12, 4),
                    },
                ))

        # long window must not exceed SLO window
        if slo.window_days >= 1 and long_m > slo.window_minutes:
            findings.append(Finding(
                "AL008", "error",
                f"long_window ({a.long_window}) exceeds SLO window ({slo.window_days}d)",
                field=f"{ctx_prefix}.long_window",
                context={"long_window": a.long_window, "slo_window_days": slo.window_days},
            ))

        # for duration sanity
        if for_m > long_m:
            findings.append(Finding(
                "AL009", "warning",
                f"'for' duration ({a.for_duration}) exceeds long_window ({a.long_window}); alert may never fire",
                field=f"{ctx_prefix}.for",
                context={"for": a.for_duration, "long_window": a.long_window},
            ))

        # budget consumption per alert
        if slo.window_days >= 1 and budget > 0:
            consumed = _budget_consumed_fraction(long_m, a.burn_rate, slo.window_minutes)
            budget_pct = consumed * 100.0
            exhaustion_minutes = slo.window_minutes / a.burn_rate
            findings.append(Finding(
                "AL010", "info",
                (
                    f"Alert would consume {budget_pct:.4f}% of error budget if sustained for "
                    f"{a.long_window} at {a.burn_rate}x burn; budget exhausts in "
                    f"{format_duration(max(1, int(exhaustion_minutes)))} at this rate"
                ),
                field=ctx_prefix,
                context={
                    "burn_rate": a.burn_rate,
                    "long_window": a.long_window,
                    "budget_consumed_pct": round(budget_pct, 6),
                    "budget_exhaustion_at_rate": format_duration(max(1, int(exhaustion_minutes))),
                },
            ))

            # page alerts should be fast-burn: consume noticeable budget quickly but not too much
            if a.severity == "page":
                if consumed > RECOMMENDED_PAGE_MAX_BUDGET:
                    findings.append(Finding(
                        "AL011", "warning",
                        (
                            f"Page alert consumes {budget_pct:.4f}% of budget in {a.long_window} "
                            f"(recommended <= {RECOMMENDED_PAGE_MAX_BUDGET*100:.1f}% for fast-burn page)"
                        ),
                        field=ctx_prefix,
                        context={
                            "budget_consumed_pct": round(budget_pct, 6),
                            "recommended_max_pct": RECOMMENDED_PAGE_MAX_BUDGET * 100,
                        },
                    ))
                if a.burn_rate < 2:
                    findings.append(Finding(
                        "AL012", "warning",
                        f"Page alert burn_rate {a.burn_rate}x is low; pages should indicate urgent burn (typically >= 2x)",
                        field=f"{ctx_prefix}.burn_rate",
                        context={"burn_rate": a.burn_rate},
                    ))
            if a.severity == "ticket":
                if consumed > RECOMMENDED_TICKET_MAX_BUDGET:
                    findings.append(Finding(
                        "AL013", "warning",
                        (
                            f"Ticket alert consumes {budget_pct:.4f}% of budget in {a.long_window} "
                            f"(recommended <= {RECOMMENDED_TICKET_MAX_BUDGET*100:.1f}% for slow-burn ticket)"
                        ),
                        field=ctx_prefix,
                        context={
                            "budget_consumed_pct": round(budget_pct, 6),
                            "recommended_max_pct": RECOMMENDED_TICKET_MAX_BUDGET * 100,
                        },
                    ))
                if a.burn_rate > 20:
                    findings.append(Finding(
                        "AL014", "warning",
                        f"Ticket alert burn_rate {a.burn_rate}x is very high; consider paging for fast burns",
                        field=f"{ctx_prefix}.burn_rate",
                        context={"burn_rate": a.burn_rate},
                    ))

        # duplicate detection
        key = (a.long_window, a.short_window, a.burn_rate, a.severity)
        if key in seen_pairs:
            findings.append(Finding(
                "AL015", "error",
                f"Duplicate alert window: severity={a.severity} long={a.long_window} short={a.short_window} burn_rate={a.burn_rate}",
                field=ctx_prefix,
                context={"long_window": a.long_window, "short_window": a.short_window, "burn_rate": a.burn_rate, "severity": a.severity},
            ))
        seen_pairs.add(key)

    # --- coverage checks ---
    if page_count == 0:
        findings.append(Finding(
            "COV001", "warning",
            "No 'page' severity alerts defined; fast budget exhaustion may go unnoticed",
            field="alerts",
        ))
    if ticket_count == 0:
        findings.append(Finding(
            "COV002", "warning",
            "No 'ticket' severity alerts defined; slow budget leaks may go unnoticed",
            field="alerts",
        ))

    # Multi-window coverage sanity: need at least 2 windows for recommended MWMB
    if len(alerts) < 2:
        findings.append(Finding(
            "COV003", "warning",
            "Fewer than 2 alert windows defined; SRE workbook recommends multi-window multi-burn-rate coverage",
            field="alerts",
            context={"alert_count": len(alerts)},
        ))

    # Check we have both a short fast-burn and a longer slow-burn
    if alerts:
        max_burn = max(a.burn_rate for a in alerts)
        min_burn = min(a.burn_rate for a in alerts)
        if max_burn < 5:
            findings.append(Finding(
                "COV004", "warning",
                f"Highest burn_rate is {max_burn}x; no fast-burn detection (recommended >= 14.4x for 1h/5m page on 30d SLO)",
                field="alerts",
                context={"max_burn_rate": max_burn},
            ))
        if min_burn > 3:
            findings.append(Finding(
                "COV005", "warning",
                f"Lowest burn_rate is {min_burn}x; no slow-burn detection (recommended <= 3x for ticket windows)",
                field="alerts",
                context={"min_burn_rate": min_burn},
            ))

    # --- score ---
    errors = [f for f in findings if f.severity == "error"]
    warnings = [f for f in findings if f.severity == "warning"]
    score = max(0, 100 - (len(errors) * 25) - (len(warnings) * 5))

    ok = len(errors) == 0
    stats = {
        "slo_name": slo.name,
        "service": slo.service,
        "objective": slo.objective,
        "window_days": slo.window_days,
        "error_budget_fraction": round(slo.error_budget, 8) if 0 < slo.objective < 100 else None,
        "alert_count": len(alerts),
        "page_alerts": page_count,
        "ticket_alerts": ticket_count,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "info_count": len([f for f in findings if f.severity == "info"]),
        "score": score,
    }
    return EvaluationResult(ok=ok, findings=tuple(findings), score=score, stats=stats)
