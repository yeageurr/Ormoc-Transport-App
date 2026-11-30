"""Export route-matched GPS snapshots from completed trips for ETA training."""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))
load_dotenv(BACKEND_ROOT / ".env")

from app.database import SessionLocal  # noqa: E402
from app.models.trip import Trip  # noqa: E402
from app.services.route_progress import remaining_route_distance_km  # noqa: E402

MANILA = ZoneInfo("Asia/Manila")
OUTPUT_COLUMNS = [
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


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def collect_rows() -> tuple[list[dict[str, object]], dict[str, int]]:
    db = SessionLocal()
    rows: list[dict[str, object]] = []
    skipped = {"missing_geometry": 0, "missing_route_stats": 0, "off_route_or_invalid_fix": 0}
    try:
        trips = db.query(Trip).filter(Trip.is_complete.is_(True), Trip.time_arrived.isnot(None)).all()
        for trip in trips:
            # Current no-dispatch trips store their route directly. Training
            # combines eligible completed trips from all Driver accounts and
            # groups by trip_id; Driver/account identity is not a model feature.
            route = trip.route
            if route is None:
                skipped["missing_route_stats"] += 1
                continue
            route_distance = float(route.distance or 0)
            average_duration = float(route.average_travel_duration or 0)
            if route_distance <= 0 or average_duration <= 0:
                skipped["missing_route_stats"] += 1
                continue
            is_returning = str(getattr(trip.status, "value", trip.status)).lower() == "returning"
            if not route.route_geometry:
                skipped["missing_geometry"] += 1
                continue

            departed = _as_utc(trip.time_departed)
            arrived = _as_utc(trip.time_arrived)
            for gps in sorted(trip.gps_logs, key=lambda item: _as_utc(item.recorded_at)):
                recorded = _as_utc(gps.recorded_at)
                if recorded < departed or recorded > arrived:
                    skipped["off_route_or_invalid_fix"] += 1
                    continue
                progress = remaining_route_distance_km(
                    route.route_geometry,
                    float(gps.latitude),
                    float(gps.longitude),
                    route_distance,
                    returning=is_returning,
                )
                if progress is None:
                    skipped["off_route_or_invalid_fix"] += 1
                    continue
                remaining_km, _snap_meters = progress
                local_time = recorded.astimezone(MANILA)
                rows.append({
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
        return rows, skipped
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "ai_ml" / "data" / "trips_export.csv")
    args = parser.parse_args()
    rows, skipped = collect_rows()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    eligible_trip_count = len({row["trip_id"] for row in rows})
    print(
        f"Exported {len(rows)} GPS snapshots from {eligible_trip_count} completed trips "
        f"across all Driver accounts to {args.output}"
    )
    print(f"Skipped records: {skipped}")


if __name__ == "__main__":
    main()
