"""Mark only explicitly supplied trip IDs as test trips."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))
load_dotenv(BACKEND_ROOT / ".env")

from app.database import SessionLocal  # noqa: E402
from app.models.trip import Trip  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trip_ids", nargs="+", type=int)
    args = parser.parse_args()
    trip_ids = sorted(set(args.trip_ids))

    db = SessionLocal()
    try:
        trips = db.query(Trip).filter(Trip.trip_id.in_(trip_ids)).all()
        found_ids = {trip.trip_id for trip in trips}
        missing_ids = sorted(set(trip_ids) - found_ids)
        if missing_ids:
            raise SystemExit(f"Unknown trip ID(s); nothing changed: {missing_ids}")
        for trip in trips:
            trip.is_test = True
        db.commit()
        print(f"Marked {len(trips)} trip(s) as test: {trip_ids}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
