"""Domain model for SLO burn-rate policies.

All calculations follow the Google SRE Workbook multi-window, multi-burn-rate
alerting model. Built by Baysöz Labs <baysozlabs@proton.me>.
"""

from __future__ import annotations

from dataclasses import dataclass, field as dc_field
from typing import Any

SEVERITIES = ("page", "ticket")
WINDOW_UNITS = {"m": 1, "h": 60, "d": 1440}


def parse_duration_minutes(value: str) -> int:
    """Parse a duration string like '5m', '1h', '30d' into minutes."""
    if not isinstance(value, str) or not value:
        raise ValueError(f"invalid duration: {value!r}")
    value = value.strip()
    num = ""
    unit = ""
    for ch in value:
        if ch.isdigit():
            num += ch
        else:
            unit += ch
    if not num or unit not in WINDOW_UNITS:
        raise ValueError(f"invalid duration: {value!r}")
    minutes = int(num)
    if minutes < 0:
        raise ValueError(f"duration must not be negative: {value!r}")
    return minutes * WINDOW_UNITS[unit]


def format_duration(minutes: int) -> str:
    if minutes % 1440 == 0:
        return f"{minutes // 1440}d"
    if minutes % 60 == 0:
        return f"{minutes // 60}h"
    return f"{minutes}m"


@dataclass(frozen=True)
class BurnRateWindow:
    long_window: str
    short_window: str
    burn_rate: float
    severity: str
    for_duration: str = "0m"

    @property
    def long_minutes(self) -> int:
        return parse_duration_minutes(self.long_window)

    @property
    def short_minutes(self) -> int:
        return parse_duration_minutes(self.short_window)

    @property
    def for_minutes(self) -> int:
        return parse_duration_minutes(self.for_duration)


@dataclass(frozen=True)
class SLOSpec:
    name: str
    service: str
    objective: float  # e.g. 99.9
    window_days: int  # e.g. 30
    sli: str  # human description / metric name hint
    kind: str = "availability"  # availability | latency | error_rate
    labels: dict[str, str] = dc_field(default_factory=dict)
    annotations: dict[str, str] = dc_field(default_factory=dict)

    @property
    def error_budget(self) -> float:
        """Error budget as a fraction (0..1)."""
        return 1.0 - (self.objective / 100.0)

    @property
    def window_minutes(self) -> int:
        return self.window_days * 24 * 60


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str  # error | warning | info
    message: str
    field: str = ""
    context: dict[str, Any] = dc_field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "message": self.message,
        }
        if self.field:
            out["field"] = self.field
        if self.context:
            out["context"] = self.context
        return out
