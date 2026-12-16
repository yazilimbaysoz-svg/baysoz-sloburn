"""Adversarial burn simulation.

Given an SLO policy and a synthetic error-rate timeline, determine when each
alert would fire. This makes the oracle "live" and falsifiable: users can
replay incidents and see detection latency / budget impact.

No network. Deterministic.
Built by Baysöz Labs <baysozlabs@proton.me>.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .model import parse_duration_minutes
from .policy import SLOPolicy, PolicyError


@dataclass(frozen=True)
class BurnSample:
    """A point-in-time error rate observation.

    error_rate is a fraction 0..1 representing bad events / total events
    over the sampling interval.
    """
    minute: int
    error_rate: float


@dataclass(frozen=True)
class AlertFiring:
    alert_index: int
    severity: str
    burn_rate_threshold: float
    long_window: str
    short_window: str
    fired_at_minute: int
    observed_burn_rate_long: float
    observed_burn_rate_short: float
    budget_consumed_pct_at_fire: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "alert_index": self.alert_index,
            "severity": self.severity,
            "burn_rate_threshold": self.burn_rate_threshold,
            "long_window": self.long_window,
            "short_window": self.short_window,
            "fired_at_minute": self.fired_at_minute,
            "observed_burn_rate_long": round(self.observed_burn_rate_long, 6),
            "observed_burn_rate_short": round(self.observed_burn_rate_short, 6),
            "budget_consumed_pct_at_fire": round(self.budget_consumed_pct_at_fire, 6),
        }


@dataclass(frozen=True)
class SimulationResult:
    slo_name: str
    objective: float
    window_days: int
    samples: int
    firings: tuple[AlertFiring, ...]
    total_budget_consumed_pct: float
    max_observed_burn_rate: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "slo_name": self.slo_name,
            "objective": self.objective,
            "window_days": self.window_days,
            "samples": self.samples,
            "firings": [f.to_dict() for f in self.firings],
            "total_budget_consumed_pct": round(self.total_budget_consumed_pct, 6),
            "max_observed_burn_rate": round(self.max_observed_burn_rate, 6),
        }


def parse_samples(data: Any) -> list[BurnSample]:
    if not isinstance(data, list) or not data:
        raise PolicyError("samples must be a non-empty list")
    out: list[BurnSample] = []
    for i, item in enumerate(data):
        if not isinstance(item, dict):
            raise PolicyError(f"samples[{i}] must be a mapping")
        minute = item.get("minute")
        error_rate = item.get("error_rate")
        if isinstance(minute, bool) or not isinstance(minute, int) or minute < 0:
            raise PolicyError(f"samples[{i}].minute must be a non-negative integer")
        if isinstance(error_rate, bool) or not isinstance(error_rate, (int, float)):
            raise PolicyError(f"samples[{i}].error_rate must be a number")
        er = float(error_rate)
        if not math.isfinite(er) or er < 0 or er > 1:
            raise PolicyError(f"samples[{i}].error_rate must be finite and between 0 and 1")
        out.append(BurnSample(minute=minute, error_rate=er))
    out.sort(key=lambda s: s.minute)
    # validate strictly increasing minutes
    for i in range(1, len(out)):
        if out[i].minute == out[i - 1].minute:
            raise PolicyError(f"duplicate sample minute: {out[i].minute}")
    return out


def _avg_error_rate(samples: list[BurnSample], end_minute: int, window_minutes: int) -> float | None:
    """Average error rate over [end_minute - window_minutes, end_minute].

    Uses samples whose minute falls within the window. Returns None if no
    samples are in window.
    """
    start = end_minute - window_minutes
    in_window = [s.error_rate for s in samples if start < s.minute <= end_minute]
    if not in_window:
        return None
    return sum(in_window) / len(in_window)


def simulate(policy: SLOPolicy, samples: list[BurnSample]) -> SimulationResult:
    slo = policy.slo
    budget = slo.error_budget
    if budget <= 0:
        raise PolicyError("SLO error budget must be > 0 for simulation")
    # normalize timeline to 1-minute resolution by using sample minutes as-is
    firings: list[AlertFiring] = []
    fired_alerts: set[int] = set()

    # total budget consumed: integrate error_rate over observed span relative to SLO window
    # approximate area using per-sample intervals
    total_error_fraction = 0.0
    for i in range(1, len(samples)):
        dt = samples[i].minute - samples[i - 1].minute
        total_error_fraction += samples[i - 1].error_rate * dt
    # last sample holds until end
    total_error_fraction += samples[-1].error_rate * 0
    # budget consumed as fraction of SLO window budget
    # budget in "error-minutes" = budget * slo_window_minutes
    budget_minutes = budget * slo.window_minutes
    total_budget_consumed_pct = (total_error_fraction / budget_minutes) * 100.0 if budget_minutes > 0 else 0.0

    max_burn = 0.0
    for s in samples:
        br = s.error_rate / budget
        if br > max_burn:
            max_burn = br

    # evaluate each alert at each sample point
    for s in samples:
        for idx, alert in enumerate(policy.alerts):
            if idx in fired_alerts:
                continue
            try:
                long_m = parse_duration_minutes(alert.long_window)
                short_m = parse_duration_minutes(alert.short_window)
            except ValueError:
                continue
            if alert.burn_rate <= 0:
                continue
            long_avg = _avg_error_rate(samples, s.minute, long_m)
            short_avg = _avg_error_rate(samples, s.minute, short_m)
            if long_avg is None or short_avg is None:
                continue
            long_burn = long_avg / budget
            short_burn = short_avg / budget
            if long_burn >= alert.burn_rate and short_burn >= alert.burn_rate:
                # budget consumed at fire time
                consumed_at_fire = 0.0
                for i in range(1, len(samples)):
                    if samples[i].minute > s.minute:
                        break
                    dt = samples[i].minute - samples[i - 1].minute
                    consumed_at_fire += samples[i - 1].error_rate * dt
                budget_consumed_pct_at_fire = (consumed_at_fire / budget_minutes) * 100.0 if budget_minutes > 0 else 0.0
                firings.append(AlertFiring(
                    alert_index=idx,
                    severity=alert.severity,
                    burn_rate_threshold=alert.burn_rate,
                    long_window=alert.long_window,
                    short_window=alert.short_window,
                    fired_at_minute=s.minute,
                    observed_burn_rate_long=long_burn,
                    observed_burn_rate_short=short_burn,
                    budget_consumed_pct_at_fire=budget_consumed_pct_at_fire,
                ))
                fired_alerts.add(idx)

    return SimulationResult(
        slo_name=slo.name,
        objective=slo.objective,
        window_days=slo.window_days,
        samples=len(samples),
        firings=tuple(firings),
        total_budget_consumed_pct=total_budget_consumed_pct,
        max_observed_burn_rate=max_burn,
    )
