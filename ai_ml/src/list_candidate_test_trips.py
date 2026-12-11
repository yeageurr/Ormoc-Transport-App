"""List completed trips that may be test trips for human review."""

from __future__ import annotations

import sys
from datetime import timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import func

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))
load_dotenv(BACKEND_ROOT / ".env")

from app.database import SessionLocal  # noqa: E402
from app.models.gps_log import GpsLog  # noqa: E402
from app.models.trip import Trip  # noqa: E402


def main() -> None:
    db = SessionLocal()
    try:
        trips = (
            db.query(Trip)
            .filter(Trip.is_complete.is_(True), Trip.time_arrived.isnot(None))
            .order_by(Trip.time_departed.asc())
            .all()
        )
        print("trip_id,route_id,route,duration_minutes,gps_ping_count,time_departed,time_arrived")
        for trip in trips:
            departed = trip.time_departed
            arrived = trip.time_arrived
            if departed.tzinfo is None:
                departed = departed.replace(tzinfo=timezone.utc)
            if arrived.tzinfo is None:
                arrived = arrived.replace(tzinfo=timezone.utc)
            duration = max(0.0, (arrived - departed).total_seconds() / 60)
            ping_count = int(
                db.query(func.count(GpsLog.gps_log_id))
                .filter(GpsLog.trip_id == trip.trip_id)
                .scalar()
                or 0
            )
            if duration >= 3 and ping_count >= 10:
                continue
            route = trip.route.destination.name if trip.route and trip.route.destination else "Unknown"
            print(
                f"{trip.trip_id},{trip.route_id},{route},{duration:.2f},{ping_count},"
                f"{departed.isoformat()},{arrived.isoformat()}"
            )
    finally:
        db.close()


if __name__ == "__main__":
    main()
