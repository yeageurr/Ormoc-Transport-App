from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.services.trip_completion import complete_trip


class QueryStub:
    def filter(self, *args, **kwargs):
        return self

    def scalar(self):
        return None

    def order_by(self, *args, **kwargs):
        return self

    def all(self):
        return []


class SessionStub:
    def query(self, *args, **kwargs):
        return QueryStub()

    def add(self, item):
        pass


def make_trip():
    return SimpleNamespace(
        is_complete=False,
        time_departed=datetime(2026, 12, 1, tzinfo=timezone.utc),
        time_arrived=None,
        trip_duration_minutes=None,
        average_speed_km=None,
        distance_traveled_km=None,
        completion_reason=None,
        vehicle=None,
        trip_id=41,
    )


@pytest.mark.parametrize("reason", ["driver", "auto"])
def test_complete_trip_records_completion_reason(reason):
    trip = make_trip()

    complete_trip(
        SessionStub(),
        trip,
        datetime(2026, 12, 1, 0, 30, tzinfo=timezone.utc),
        completion_reason=reason,
    )

    assert trip.is_complete is True
    assert trip.completion_reason == reason
    assert trip.trip_duration_minutes == 30


def test_complete_trip_rejects_unknown_completion_reason():
    with pytest.raises(ValueError, match="completion_reason must be"):
        complete_trip(
            SessionStub(),
            make_trip(),
            datetime.now(timezone.utc),
            completion_reason="unknown",
        )
