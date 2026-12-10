"""Shared, ordered study eligibility rules for completed trip legs."""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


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
    """Return the first failed rule in RULE_ORDER, or None when eligible."""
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


def summarize_legs(
    legs: Iterable[dict[str, Any]],
    thresholds: EligibilityThresholds,
) -> dict[str, Any]:
    """Apply exclusive rules and return eligible legs plus auditable counts."""
    counts = {rule: 0 for rule in REMOVAL_RULES}
    not_completed_count = 0
    eligible: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    eligible_per_route: dict[str, int] = {}
    seen_ids: set[str] = set()

    for leg in legs:
        trip_id = str(leg["trip_id"])
        if trip_id in seen_ids:
            raise ValueError(f"Duplicate trip_id in eligibility input: {trip_id}")
        seen_ids.add(trip_id)
        route_key = str(leg.get("route_key") or "unknown")
        eligible_per_route.setdefault(route_key, 0)
        reason = first_exclusion_reason(leg, thresholds)
        if reason is not None:
            if reason == "not_completed":
                not_completed_count += 1
            else:
                counts[reason] += 1
            removed.append({"trip_id": leg["trip_id"], "reason": reason})
            continue
        eligible.append(leg)
        eligible_per_route[route_key] = eligible_per_route.get(route_key, 0) + 1

    return {
        "thresholds": asdict(thresholds),
        "total_legs": len(seen_ids),
        "eligible_leg_count": len(eligible),
        "not_completed_count": not_completed_count,
        "per_rule_counts": counts,
        "eligible_legs_per_route": dict(sorted(eligible_per_route.items())),
        "removed_trips": removed,
        "eligible_legs": eligible,
    }


def write_manifest(path: Path, summary: dict[str, Any], *, csv_row_count: int) -> None:
    """Write the agreed JSON sidecar format for an exported training CSV."""
    manifest = {
        "manifest_version": 1,
        "export_timestamp": datetime.now(timezone.utc).isoformat(),
        "thresholds": summary["thresholds"],
        "csv_row_count": csv_row_count,
        "total_legs": summary["total_legs"],
        "eligible_leg_count": summary["eligible_leg_count"],
        "not_completed_count": summary["not_completed_count"],
        "per_rule_counts": summary["per_rule_counts"],
        "eligible_legs_per_route": summary["eligible_legs_per_route"],
        "removed_trips": summary["removed_trips"],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def load_and_validate_manifest(path: Path, *, csv_row_count: int) -> dict[str, Any]:
    """Refuse training when the sidecar is missing or disagrees with the CSV."""
    if not path.is_file():
        raise ValueError(
            f"Eligibility manifest is required but missing: {path}. "
            "Re-export the training data before training."
        )
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Could not read eligibility manifest {path}: {error}") from error
    expected_rows = manifest.get("csv_row_count")
    if expected_rows != csv_row_count:
        raise ValueError(
            "Eligibility manifest row count does not match the CSV: "
            f"manifest={expected_rows}, csv={csv_row_count}. Re-export the training data."
        )
    try:
        thresholds = EligibilityThresholds(**manifest["thresholds"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"Eligibility manifest has invalid thresholds: {error}") from error
    manifest["thresholds"] = asdict(thresholds)
    if set(manifest.get("per_rule_counts", {})) != set(REMOVAL_RULES):
        raise ValueError("Eligibility manifest does not contain all required per-rule counts")
    return manifest


def print_manifest_summary(manifest: dict[str, Any], *, prefix: str = "Eligibility") -> None:
    print(f"{prefix} thresholds: {manifest['thresholds']}")
    print(f"{prefix} not completed / no arrival: {manifest['not_completed_count']}")
    print(f"{prefix} per-rule removed legs: {manifest['per_rule_counts']}")
    print(f"{prefix} eligible legs per route: {manifest['eligible_legs_per_route']}")
    print(
        f"{prefix} totals: {manifest['eligible_leg_count']} eligible / "
        f"{manifest['total_legs']} considered; CSV rows={manifest['csv_row_count']}"
    )
