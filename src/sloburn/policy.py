"""Policy loading and normalization.

Accepts a strict YAML/JSON-compatible dict structure. No network, no eval.
Built by Baysöz Labs <baysozlabs@proton.me>.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .model import BurnRateWindow, SLOSpec


class PolicyError(ValueError):
    """Raised when a policy file is structurally invalid."""


@dataclass(frozen=True)
class SLOPolicy:
    api_version: str
    slo: SLOSpec
    alerts: tuple[BurnRateWindow, ...]


def _require_dict(value: Any, ctx: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PolicyError(f"{ctx} must be a mapping")
    return value


def _require_str(value: Any, ctx: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PolicyError(f"{ctx} must be a non-empty string")
    return value.strip()


def _require_number(value: Any, ctx: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PolicyError(f"{ctx} must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise PolicyError(f"{ctx} must be finite")
    return number


def _require_int(value: Any, ctx: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise PolicyError(f"{ctx} must be an integer")
    return value


def _optional_str_map(value: Any, ctx: str) -> dict[str, str]:
    if value is None:
        return {}
    mapping = _require_dict(value, ctx)
    out: dict[str, str] = {}
    for k, v in mapping.items():
        if not isinstance(k, str) or not isinstance(v, str):
            raise PolicyError(f"{ctx} keys and values must be strings")
        out[k] = v
    return out


def parse_policy(data: Any) -> SLOPolicy:
    root = _require_dict(data, "policy")
    api_version = _require_str(root.get("apiVersion", "sloburn/v1"), "apiVersion")
    if api_version != "sloburn/v1":
        raise PolicyError(f"unsupported apiVersion: {api_version!r}; expected 'sloburn/v1'")

    slo_raw = _require_dict(root.get("slo"), "slo")
    name = _require_str(slo_raw.get("name"), "slo.name")
    service = _require_str(slo_raw.get("service"), "slo.service")
    objective = _require_number(slo_raw.get("objective"), "slo.objective")
    window_days = _require_int(slo_raw.get("window_days"), "slo.window_days")
    sli = _require_str(slo_raw.get("sli"), "slo.sli")
    kind = _require_str(slo_raw.get("kind", "availability"), "slo.kind")
    labels = _optional_str_map(slo_raw.get("labels"), "slo.labels")
    annotations = _optional_str_map(slo_raw.get("annotations"), "slo.annotations")

    slo = SLOSpec(
        name=name,
        service=service,
        objective=objective,
        window_days=window_days,
        sli=sli,
        kind=kind,
        labels=labels,
        annotations=annotations,
    )

    alerts_raw = root.get("alerts")
    if not isinstance(alerts_raw, list) or not alerts_raw:
        raise PolicyError("alerts must be a non-empty list")
    alerts: list[BurnRateWindow] = []
    for i, item in enumerate(alerts_raw):
        ctx = f"alerts[{i}]"
        a = _require_dict(item, ctx)
        alerts.append(
            BurnRateWindow(
                long_window=_require_str(a.get("long_window"), f"{ctx}.long_window"),
                short_window=_require_str(a.get("short_window"), f"{ctx}.short_window"),
                burn_rate=_require_number(a.get("burn_rate"), f"{ctx}.burn_rate"),
                severity=_require_str(a.get("severity"), f"{ctx}.severity"),
                for_duration=str(a.get("for", "0m")),
            )
        )

    return SLOPolicy(api_version=api_version, slo=slo, alerts=tuple(alerts))
