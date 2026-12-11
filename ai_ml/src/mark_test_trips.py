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


def mark_test_trips(db, trip_ids: list[int], *, dry_run: bool = False) -> list[int]:
    trips = db.query(Trip).filter(Trip.trip_id.in_(trip_ids)).all()
    found_ids = {trip.trip_id for trip in trips}
    missing_ids = sorted(set(trip_ids) - found_ids)
    if missing_ids:
        raise ValueError(f"Unknown trip ID(s); nothing changed: {missing_ids}")

    changed_ids = sorted(trip.trip_id for trip in trips if not trip.is_test)
    if dry_run:
        return changed_ids

    for trip in trips:
        if not trip.is_test:
            trip.is_test = True
    if changed_ids:
        db.commit()
    return changed_ids


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trip_ids", nargs="+", type=int)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show rows that would change without updating the database",
    )
    args = parser.parse_args()
    trip_ids = sorted(set(args.trip_ids))

    db = SessionLocal()
    try:
        changed_ids = mark_test_trips(db, trip_ids, dry_run=args.dry_run)
        if args.dry_run:
            print("DRY RUN — no database changes were made.")
            if changed_ids:
                print("Rows that would change (trip_id, is_test: false -> true):")
                for trip_id in changed_ids:
                    print(f"{trip_id}, false -> true")
            else:
                print("No rows require changes; all selected trips are already marked as test.")
        else:
            print(f"Marked {len(changed_ids)} trip(s) as test: {changed_ids}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
