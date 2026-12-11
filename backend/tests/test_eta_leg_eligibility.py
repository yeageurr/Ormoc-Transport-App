from datetime import datetime, timezone

import pytest
import pandas as pd

from ai_ml.src.leg_eligibility import (
    EligibilityThresholds,
    load_and_validate_manifest,
    summarize_legs,
    write_manifest,
)
from ai_ml.src.train_model import LEG_METADATA_COLUMNS, _validate_export_eligibility


def leg(trip_id: int, **overrides):
    record = {
        "trip_id": trip_id,
        "route_key": "2: Albuera",
        "is_complete": True,
        "time_arrived": datetime.now(timezone.utc).isoformat(),
        "completion_reason": "driver",
        "is_test": False,
        "duration_minutes": 30,
        "gps_ping_count": 12,
        "matched_ping_count": 11,
    }
    record.update(overrides)
    return record


def test_exclusion_counts_are_exclusive_and_follow_fixed_priority():
    legs = [
        leg(1, is_complete=False, completion_reason="auto", is_test=True),
        leg(2, completion_reason="auto", is_test=True),
        leg(3, is_test=True, duration_minutes=1),
        leg(4, duration_minutes=1, gps_ping_count=0),
        leg(5, duration_minutes=181, gps_ping_count=0),
        leg(6, gps_ping_count=9, matched_ping_count=0),
        leg(7, matched_ping_count=9),
        leg(8, route_key="5: Valencia"),
    ]

    summary = summarize_legs(legs, EligibilityThresholds())

    assert summary["not_completed_count"] == 1
    assert summary["per_rule_counts"] == {
        "auto_ended": 1,
        "test_flagged": 1,
        "too_short": 1,
        "too_long": 1,
        "too_few_pings": 1,
        "too_few_matched_pings": 1,
    }
    assert summary["eligible_leg_count"] == 1
    assert summary["eligible_legs_per_route"] == {"2: Albuera": 0, "5: Valencia": 1}
    assert summary["removed_trips"] == [
        {"trip_id": 1, "reason": "not_completed"},
        {"trip_id": 2, "reason": "auto_ended"},
        {"trip_id": 3, "reason": "test_flagged"},
        {"trip_id": 4, "reason": "too_short"},
        {"trip_id": 5, "reason": "too_long"},
        {"trip_id": 6, "reason": "too_few_pings"},
        {"trip_id": 7, "reason": "too_few_matched_pings"},
    ]


def test_thresholds_are_configurable():
    summary = summarize_legs(
        [leg(1, duration_minutes=5, gps_ping_count=4, matched_ping_count=3)],
        EligibilityThresholds(min_minutes=5, max_minutes=10, min_pings=4, min_matched_pings=3),
    )
    assert summary["eligible_leg_count"] == 1


def test_manifest_records_summary_and_validates_csv_row_count(tmp_path):
    summary = summarize_legs([leg(1)], EligibilityThresholds())
    path = tmp_path / "trips_export.manifest.json"
    write_manifest(path, summary, csv_row_count=11)

    manifest = load_and_validate_manifest(path, csv_row_count=11)

    assert manifest["thresholds"] == {
        "min_minutes": 3,
        "max_minutes": 180,
        "min_pings": 10,
        "min_matched_pings": 10,
    }
    assert manifest["eligible_legs_per_route"] == {"2: Albuera": 1}
    assert manifest["not_completed_count"] == 0
    assert manifest["removed_trips"] == []
    with pytest.raises(ValueError, match="row count does not match"):
        load_and_validate_manifest(path, csv_row_count=10)


def test_manifest_is_required(tmp_path):
    with pytest.raises(ValueError, match="required but missing"):
        load_and_validate_manifest(tmp_path / "missing.json", csv_row_count=0)


def _export_rows(route_counts):
    records = []
    trip_id = 1
    for route_key, count in route_counts.items():
        for _ in range(count):
            records.append({
                "trip_id": trip_id,
                "route_key": route_key,
                "is_complete": True,
                "time_arrived": "2026-12-01T08:30:00+00:00",
                "completion_reason": "driver",
                "is_test": False,
                "duration_minutes": 30,
                "gps_ping_count": 10,
                "matched_ping_count": 10,
            })
            trip_id += 1
    return pd.DataFrame(records, columns=("trip_id", *LEG_METADATA_COLUMNS))


def _export_manifest(route_counts, eligible_leg_count):
    return {
        "thresholds": {
            "min_minutes": 3,
            "max_minutes": 180,
            "min_pings": 10,
            "min_matched_pings": 10,
        },
        "eligible_leg_count": eligible_leg_count,
        "eligible_legs_per_route": route_counts,
    }


def test_export_eligibility_accepts_manifest_zero_count_route_absent_from_csv():
    raw = _export_rows({"2: Albuera": 8})
    manifest = _export_manifest({"2: Albuera": 8, "6: Montebello": 0}, 8)

    filtered = _validate_export_eligibility(raw, manifest)

    assert len(filtered) == 8


def test_export_eligibility_still_rejects_nonzero_route_count_mismatch():
    raw = _export_rows({"2: Albuera": 8})
    manifest = _export_manifest({"2: Albuera": 7}, 8)

    with pytest.raises(ValueError, match="route counts do not match"):
        _validate_export_eligibility(raw, manifest)


def test_export_eligibility_rejects_nonzero_route_missing_from_manifest():
    raw = _export_rows({"2: Albuera": 1})
    manifest = _export_manifest({}, 1)

    with pytest.raises(ValueError, match="route counts do not match"):
        _validate_export_eligibility(raw, manifest)


def test_export_eligibility_rejects_nonzero_route_missing_from_csv():
    raw = _export_rows({})
    manifest = _export_manifest({"2: Albuera": 1}, 0)

    with pytest.raises(ValueError, match="route counts do not match"):
        _validate_export_eligibility(raw, manifest)
