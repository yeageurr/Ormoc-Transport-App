"""Export eligible, route-matched GPS snapshots for ETA training."""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from sqlalchemy import func

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))
load_dotenv(BACKEND_ROOT / ".env")

from app.database import SessionLocal  # noqa: E402
from app.models.gps_log import GpsLog  # noqa: E402
from app.models.trip import Trip  # noqa: E402
from app.services.route_progress import remaining_route_distance_km  # noqa: E402

try:
    from .leg_eligibility import (  # noqa: E402
        EligibilityThresholds,
        first_exclusion_reason,
        print_manifest_summary,
        summarize_legs,
        write_manifest,
    )
except ImportError:  # Support direct script execution from ai_ml/.
    from leg_eligibility import (  # noqa: E402
        EligibilityThresholds,
        first_exclusion_reason,
        print_manifest_summary,
        summarize_legs,
        write_manifest,
    )

MANILA = ZoneInfo("Asia/Manila")
FEATURE_COLUMNS = [
    "trip_id",
    "route_id",
    "recorded_at",
    "remaining_distance_km",
    "route_distance_km",
    "current_speed_kmh",
    "route_average_speed_kmh",
    "trip_elapsed_minutes",
    "local_hour",
    "day_of_week",
    "is_returning",
    "eta_remaining_minutes",
]
LEG_METADATA_COLUMNS = [
    "route_key",
    "is_complete",
    "time_arrived",
    "completion_reason",
    "is_test",
    "duration_minutes",
    "gps_ping_count",
    "matched_ping_count",
]
OUTPUT_COLUMNS = FEATURE_COLUMNS + LEG_METADATA_COLUMNS


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def collect_rows(
    thresholds: EligibilityThresholds,
) -> tuple[list[dict[str, object]], dict[str, object], dict[str, int]]:
    db = SessionLocal()
    candidate_legs: list[dict[str, object]] = []
    rows_by_trip: dict[str, list[dict[str, object]]] = {}
    skipped_pings = {"outside_trip_window": 0, "off_route_or_invalid_fix": 0}
    try:
        trips = db.query(Trip).all()
        for trip in trips:
            route = trip.route
            route_key = (
                f"{route.route_id}: {route.destination.name if route.destination else 'Unnamed route'}"
                if route is not None else "unknown"
            )
            departed = _as_utc(trip.time_departed) if trip.time_departed is not None else None
            arrived = _as_utc(trip.time_arrived) if trip.time_arrived is not None else None
            duration_minutes = (
                max(0.0, (arrived - departed).total_seconds() / 60)
                if departed is not None and arrived is not None else None
            )
            leg: dict[str, object] = {
                "trip_id": trip.trip_id,
                "route_id": route.route_id if route is not None else None,
                "route_key": route_key,
                "is_complete": bool(trip.is_complete),
                "time_arrived": arrived.isoformat() if arrived is not None else None,
                "completion_reason": trip.completion_reason,
                "is_test": bool(trip.is_test),
                "duration_minutes": duration_minutes,
                "gps_ping_count": int(
                    db.query(func.count(GpsLog.gps_log_id))
                    .filter(GpsLog.trip_id == trip.trip_id)
                    .scalar()
                    or 0
                ),
                "matched_ping_count": 0,
            }
            candidate_legs.append(leg)

            # Apply the fixed priority through raw ping count before doing the
            # more expensive route projection work.
            if first_exclusion_reason(leg, thresholds, check_matched_pings=False) is not None:
                continue
            if (
                departed is None
                or arrived is None
                or route is None
                or not route.route_geometry
                or float(route.distance or 0) <= 0
                or float(route.average_travel_duration or 0) <= 0
            ):
                continue

            route_distance = float(route.distance)
            average_duration = float(route.average_travel_duration)
            is_returning = str(getattr(trip.status, "value", trip.status)).lower() == "returning"
            matched_rows: list[dict[str, object]] = []
            gps_logs = (
                db.query(GpsLog)
                .filter(GpsLog.trip_id == trip.trip_id)
                .order_by(GpsLog.recorded_at.asc())
                .all()
            )
            for gps in gps_logs:
                recorded = _as_utc(gps.recorded_at)
                if recorded < departed or recorded > arrived:
                    skipped_pings["outside_trip_window"] += 1
                    continue
                progress = remaining_route_distance_km(
                    route.route_geometry,
                    float(gps.latitude),
                    float(gps.longitude),
                    route_distance,
                    returning=is_returning,
                )
                if progress is None:
                    skipped_pings["off_route_or_invalid_fix"] += 1
                    continue
                remaining_km, _snap_meters = progress
                local_time = recorded.astimezone(MANILA)
                matched_rows.append({
                    "trip_id": trip.trip_id,
                    "route_id": route.route_id,
                    "recorded_at": recorded.isoformat(),
                    "remaining_distance_km": round(remaining_km, 4),
                    "route_distance_km": route_distance,
                    "current_speed_kmh": max(0.0, float(gps.speed_kmh)),
                    "route_average_speed_kmh": route_distance / average_duration * 60,
                    "trip_elapsed_minutes": max(0.0, (recorded - departed).total_seconds() / 60),
                    "local_hour": local_time.hour,
                    "day_of_week": local_time.weekday(),
                    "is_returning": int(is_returning),
                    "eta_remaining_minutes": max(0.0, (arrived - recorded).total_seconds() / 60),
                })
            leg["matched_ping_count"] = len(matched_rows)
            rows_by_trip[str(trip.trip_id)] = matched_rows

        summary = summarize_legs(candidate_legs, thresholds)
        rows: list[dict[str, object]] = []
        for leg in summary["eligible_legs"]:
            trip_id = str(leg["trip_id"])
            metadata = {column: leg[column] for column in LEG_METADATA_COLUMNS}
            rows.extend({**row, **metadata} for row in rows_by_trip.get(trip_id, []))
        return rows, summary, skipped_pings
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "ai_ml" / "data" / "trips_export.csv")
    parser.add_argument("--min-minutes", type=float, default=3)
    parser.add_argument("--max-minutes", type=float, default=180)
    parser.add_argument("--min-pings", type=int, default=10)
    parser.add_argument("--min-matched-pings", type=int, default=10)
    args = parser.parse_args()
    thresholds = EligibilityThresholds(
        min_minutes=args.min_minutes,
        max_minutes=args.max_minutes,
        min_pings=args.min_pings,
        min_matched_pings=args.min_matched_pings,
    )
    rows, summary, skipped_pings = collect_rows(thresholds)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    manifest_path = args.output.with_suffix(".manifest.json")
    write_manifest(manifest_path, summary, csv_row_count=len(rows))
    print_manifest_summary({
        **summary,
        "csv_row_count": len(rows),
    }, prefix="Export eligibility")
    print(f"Exported {len(rows)} snapshots to {args.output}")
    print(f"Eligibility manifest: {manifest_path}")
    print(f"Skipped GPS pings: {skipped_pings}")


if __name__ == "__main__":
    main()
