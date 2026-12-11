"""Pure shared study-leg eligibility rules.

The ETA study exporter uses the full GPS-aware rule set. The admin summary
uses only database-retained fields because GPS logs may have been archived.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


RULE_ORDER = (
    "not_completed",
    "auto_ended",
    "test_flagged",
    "too_short",
    "too_long",
    "too_few_pings",
    "too_few_matched_pings",
)
REMOVAL_RULES = RULE_ORDER[1:]


@dataclass(frozen=True)
class EligibilityThresholds:
    min_minutes: float = 3
    max_minutes: float = 180
    min_pings: int = 10
    min_matched_pings: int = 10

    def __post_init__(self) -> None:
        if not math.isfinite(self.min_minutes) or self.min_minutes < 0:
            raise ValueError("min_minutes must be a finite non-negative number")
        if not math.isfinite(self.max_minutes) or self.max_minutes <= self.min_minutes:
            raise ValueError("max_minutes must be finite and greater than min_minutes")
        if self.min_pings < 0 or self.min_matched_pings < 0:
            raise ValueError("ping thresholds must be non-negative integers")


def _has_arrival(value: Any) -> bool:
    if value is None or value == "":
        return False
    if isinstance(value, float) and math.isnan(value):
        return False
    return True


def first_exclusion_reason(
    leg: dict[str, Any],
    thresholds: EligibilityThresholds,
    *,
    check_matched_pings: bool = True,
) -> str | None:
    """Apply the authoritative ordered rules used by the study exporter."""
    if not leg.get("is_complete") or not _has_arrival(leg.get("time_arrived")):
        return "not_completed"
    completion_reason = leg.get("completion_reason")
    if completion_reason == "auto":
        return "auto_ended"
    if completion_reason != "driver":
        raise ValueError(
            f"Completed trip {leg.get('trip_id')} has invalid completion_reason "
            f"{completion_reason!r}; apply the eligibility migration first."
        )
    if leg.get("is_test"):
        return "test_flagged"

    duration = float(leg["duration_minutes"])
    if duration < thresholds.min_minutes:
        return "too_short"
    if duration > thresholds.max_minutes:
        return "too_long"
    if int(leg["gps_ping_count"]) < thresholds.min_pings:
        return "too_few_pings"
    if check_matched_pings and int(leg["matched_ping_count"]) < thresholds.min_matched_pings:
        return "too_few_matched_pings"
    return None


def first_db_exclusion_reason(
    leg: dict[str, Any], thresholds: EligibilityThresholds
) -> str | None:
    """Classify using durable trip fields only; GPS-derived rules are omitted."""
    if not leg.get("is_complete") or not _has_arrival(leg.get("time_arrived")):
        return "not_completed"
    completion_reason = leg.get("completion_reason")
    if completion_reason == "auto":
        return "auto_ended"
    if completion_reason != "driver":
        return "invalid_completion_reason"
    if leg.get("is_test"):
        return "test_flagged"
    duration = float(leg["duration_minutes"])
    if duration < thresholds.min_minutes:
        return "too_short"
    if duration > thresholds.max_minutes:
        return "too_long"
    return None
