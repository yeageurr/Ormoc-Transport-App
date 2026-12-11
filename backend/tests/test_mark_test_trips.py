import pytest

from ai_ml.src.mark_test_trips import mark_test_trips


class QueryStub:
    def __init__(self, trips):
        self.trips = trips

    def filter(self, *args, **kwargs):
        return self

    def all(self):
        return self.trips


class SessionStub:
    def __init__(self, trips):
        self.trips = trips
        self.commits = 0

    def query(self, *args, **kwargs):
        return QueryStub(self.trips)

    def commit(self):
        self.commits += 1


def test_dry_run_lists_unmarked_ids_without_mutating_or_committing():
    trips = [type("TripRow", (), {"trip_id": 12, "is_test": False})()]
    db = SessionStub(trips)

    changed_ids = mark_test_trips(db, [12], dry_run=True)

    assert changed_ids == [12]
    assert trips[0].is_test is False
    assert db.commits == 0


def test_marking_updates_only_unmarked_trips_and_commits_once():
    trips = [
        type("TripRow", (), {"trip_id": 12, "is_test": False})(),
        type("TripRow", (), {"trip_id": 18, "is_test": True})(),
    ]
    db = SessionStub(trips)

    changed_ids = mark_test_trips(db, [12, 18])

    assert changed_ids == [12]
    assert [trip.is_test for trip in trips] == [True, True]
    assert db.commits == 1


def test_unknown_id_fails_without_committing():
    db = SessionStub([])

    with pytest.raises(ValueError, match="nothing changed"):
        mark_test_trips(db, [99])

    assert db.commits == 0
