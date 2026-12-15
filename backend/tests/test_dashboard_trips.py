from datetime import datetime, timedelta, timezone
from decimal import Decimal
from inspect import signature
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.database import get_db
from app.enums import AccountRole, TripStatus
from app.routers.dashboard_trips import read_dashboard_trip_detail, read_dashboard_trips
from app.schemas.dashboard_trips import DashboardRecentTrip, DashboardTripDetailResponse, DashboardTripsResponse
from app.services.dashboard_trips import (
  FRESH_SECONDS,
  INCOMING_DISTANCE_METERS,
  RECENT_LIMIT,
  OVERDUE_MULTIPLIER,
  STATIONARY_RADIUS_METERS,
  STATIONARY_WINDOW_MINUTES,
  _assemble_dashboard_trips,
  _build_open_pause_statement,
  _build_latest_eta_statement,
  _build_latest_gps_statement,
  _build_stationary_gps_statement,
  _build_live_trips_statement,
  _build_recent_trips_statement,
  _latest_eligible_eta_by_trip,
  distance_to_bounding_box_meters,
  get_dashboard_trip_detail,
  get_dashboard_trips,
  _is_trip_stationary,
)


NOW = datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc)


def _trip(
  trip_id,
  *,
  status=TripStatus.RETURNING,
  is_complete=False,
  is_test=False,
  time_departed=None,
  time_arrived=None,
  duration=18,
  completion_reason=None,
  latitude=11.005,
  longitude=124.607,
  recorded_at=None,
  average_duration=None,
):
  origin = SimpleNamespace(
    terminal_name="Ormoc Terminal",
    min_latitude=11.0,
    min_longitude=124.6,
    max_latitude=11.01,
    max_longitude=124.61,
  )
  destination = SimpleNamespace(name="Albuera")
  route = SimpleNamespace(
    route_id=4,
    origin=origin,
    destination=destination,
    average_travel_duration=average_duration,
  )
  vehicle = SimpleNamespace(plate_number=f"ABC{trip_id}", body_number=f"B{trip_id}")
  trip = SimpleNamespace(
    trip_id=trip_id,
    status=status,
    is_complete=is_complete,
    is_test=is_test,
    time_departed=time_departed or NOW - timedelta(minutes=12, seconds=24),
    time_arrived=time_arrived,
    trip_duration_minutes=duration,
    completion_reason=completion_reason,
    route_id=4,
    route=route,
    vehicle=vehicle,
  )
  ping = SimpleNamespace(
    trip_id=trip_id,
    gps_log_id=trip_id,
    latitude=latitude,
    longitude=longitude,
    recorded_at=recorded_at or NOW - timedelta(seconds=10),
  )
  return trip, ping


def _eta(
  trip_id,
  *,
  predicted_at,
  eta=7.5,
  failure_reason=None,
  source="trained_model",
  prediction_id=None,
):
  return SimpleNamespace(
    trip_id=trip_id,
    prediction_id=prediction_id if prediction_id is not None else trip_id,
    predicted_at=predicted_at,
    predicted_eta_minutes=eta,
    failure_reason=failure_reason,
    source=source,
  )


def _gps_ping(
  trip_id,
  *,
  latitude=11.005,
  longitude=124.607,
  recorded_at=NOW,
  gps_log_id=1,
):
  return SimpleNamespace(
    trip_id=trip_id,
    latitude=latitude,
    longitude=longitude,
    recorded_at=recorded_at,
    gps_log_id=gps_log_id,
  )


def test_distance_to_bounding_box_handles_inside_border_outside_and_corner():
  assert distance_to_bounding_box_meters(11.005, 124.605, 11.0, 124.6, 11.01, 124.61) == 0
  assert distance_to_bounding_box_meters(11.0, 124.605, 11.0, 124.6, 11.01, 124.61) == 0
  outside = distance_to_bounding_box_meters(10.9991, 124.605, 11.0, 124.6, 11.01, 124.61)
  assert 95 <= outside <= 105
  corner = distance_to_bounding_box_meters(10.999, 124.599, 11.0, 124.6, 11.01, 124.61)
  assert corner > 100


def test_assembly_includes_returning_trip_within_distance_and_excludes_far_trip():
  near_trip, near_ping = _trip(1, latitude=10.9991)
  far_trip, far_ping = _trip(2, latitude=10.9973)

  result = _assemble_dashboard_trips(
    [near_trip, far_trip], [], {1: near_ping, 2: far_ping}, {}, generated_at=NOW
  )

  assert [trip.trip_id for trip in result.incoming] == [1]
  assert result.incoming[0].distance_to_terminal_meters == 100
  assert result.outgoing == []


def test_assembly_excludes_stale_ping_outgoing_trip_and_trip_without_ping_from_incoming():
  stale_trip, stale_ping = _trip(1, latitude=11.0005, recorded_at=NOW - timedelta(seconds=FRESH_SECONDS + 1))
  outgoing_trip, outgoing_ping = _trip(2, status=TripStatus.OUTGOING)
  no_ping_trip, _ = _trip(3)

  result = _assemble_dashboard_trips(
    [stale_trip, outgoing_trip, no_ping_trip],
    [],
    {1: stale_ping, 2: outgoing_ping},
    {},
    generated_at=NOW,
  )

  assert result.incoming == []
  assert [trip.trip_id for trip in result.outgoing] == [2]


def test_test_trips_are_filtered_from_live_and_recent_lists():
  test_outgoing, test_ping = _trip(1, status=TripStatus.OUTGOING, is_test=True)
  test_returning, test_return_ping = _trip(2, is_test=True)
  test_recent, _ = _trip(3, is_complete=True, is_test=True, time_arrived=NOW)

  result = _assemble_dashboard_trips(
    [test_outgoing, test_returning],
    [test_recent],
    {1: test_ping, 2: test_return_ping},
    {},
    generated_at=NOW,
  )

  assert result.outgoing == []
  assert result.incoming == []
  assert result.recent == []


def test_route_counts_include_live_directions_and_exclude_test_and_completed_trips():
  outgoing_one, outgoing_one_ping = _trip(1, status=TripStatus.OUTGOING)
  outgoing_two, outgoing_two_ping = _trip(2, status=TripStatus.OUTGOING)
  returning, returning_ping = _trip(3, status=TripStatus.RETURNING)
  test_trip, test_ping = _trip(4, status=TripStatus.OUTGOING, is_test=True)
  completed_trip, completed_ping = _trip(5, status=TripStatus.RETURNING, is_complete=True)
  other_route_trip, other_route_ping = _trip(6, status=TripStatus.OUTGOING)
  other_route_trip.route_id = 2

  result = _assemble_dashboard_trips(
    [outgoing_one, outgoing_two, returning, test_trip, completed_trip, other_route_trip],
    [],
    {
      1: outgoing_one_ping,
      2: outgoing_two_ping,
      3: returning_ping,
      4: test_ping,
      5: completed_ping,
      6: other_route_ping,
    },
    {},
    generated_at=NOW,
  )

  assert [count.model_dump() for count in result.route_counts] == [
    {"route_id": 2, "outgoing_count": 1, "returning_count": 0},
    {"route_id": 4, "outgoing_count": 2, "returning_count": 1},
  ]


def test_route_counts_include_far_away_returning_trip_outside_incoming_list():
  far_trip, far_ping = _trip(1, status=TripStatus.RETURNING, latitude=10.99, longitude=124.607)

  result = _assemble_dashboard_trips(
    [far_trip], [], {far_trip.trip_id: far_ping}, {}, generated_at=NOW
  )

  assert result.incoming == []
  assert [count.model_dump() for count in result.route_counts] == [
    {"route_id": 4, "outgoing_count": 0, "returning_count": 1},
  ]


def test_route_counts_are_empty_without_qualifying_live_trips():
  test_trip, _ = _trip(1, is_test=True)
  completed_trip, _ = _trip(2, is_complete=True)

  result = _assemble_dashboard_trips([test_trip, completed_trip], [], {}, {}, generated_at=NOW)

  assert result.route_counts == []


@pytest.mark.parametrize(
  "prediction, expected",
  [
    (_eta(1, predicted_at=NOW - timedelta(seconds=FRESH_SECONDS + 1)), None),
    (_eta(1, predicted_at=NOW, failure_reason="error"), None),
    (_eta(1, predicted_at=NOW, source="unavailable"), None),
    (_eta(1, predicted_at=None), None),
    (_eta(1, predicted_at=NOW, eta=7.5), 7.5),
  ],
)
def test_eta_is_returned_only_for_fresh_successful_prediction(prediction, expected):
  trip, _ = _trip(1, status=TripStatus.OUTGOING)

  result = _assemble_dashboard_trips([trip], [], {}, {1: prediction}, generated_at=NOW)

  assert result.outgoing[0].eta_minutes == expected
  assert "distance_to_terminal_meters" not in result.outgoing[0].model_dump()


def test_newer_failed_or_unavailable_eta_does_not_hide_older_fresh_eligible_eta():
  older_eligible = _eta(
    1,
    prediction_id=10,
    predicted_at=NOW - timedelta(seconds=30),
    eta=8.5,
  )
  newer_failed = _eta(
    1,
    prediction_id=12,
    predicted_at=NOW - timedelta(seconds=5),
    eta=None,
    failure_reason="error",
  )
  newer_unavailable = _eta(
    1,
    prediction_id=11,
    predicted_at=NOW - timedelta(seconds=10),
    eta=None,
    source="unavailable",
  )

  latest = _latest_eligible_eta_by_trip(
    [newer_failed, newer_unavailable, older_eligible],
    now=NOW,
  )
  trip, _ = _trip(1, status=TripStatus.OUTGOING)
  result = _assemble_dashboard_trips([trip], [], {}, latest, generated_at=NOW)

  assert latest[1] is older_eligible
  assert result.outgoing[0].eta_minutes == 8.5


def test_elapsed_minutes_is_rounded_to_one_decimal():
  trip, _ = _trip(1, status=TripStatus.OUTGOING, time_departed=NOW - timedelta(minutes=12, seconds=24))

  result = _assemble_dashboard_trips([trip], [], {}, {}, generated_at=NOW)

  assert result.outgoing[0].elapsed_minutes == 12.4


@pytest.mark.parametrize(
  "elapsed, expected_overdue",
  [
    (30.1, True),
    (30.0, False),
    (29.9, False),
  ],
)
def test_overdue_uses_rounded_elapsed_and_decimal_route_average(elapsed, expected_overdue):
  trip, _ = _trip(
    1,
    status=TripStatus.OUTGOING,
    time_departed=NOW - timedelta(minutes=elapsed),
    average_duration=Decimal("20"),
  )

  result = _assemble_dashboard_trips([trip], [], {}, {}, generated_at=NOW)

  assert OVERDUE_MULTIPLIER == 1.5
  assert result.outgoing[0].elapsed_minutes == elapsed
  assert result.outgoing[0].average_duration_minutes == 20.0
  assert result.outgoing[0].overdue is expected_overdue


@pytest.mark.parametrize("average_duration", [None, Decimal("0"), Decimal("-1")])
def test_overdue_is_false_for_null_or_nonpositive_route_average(average_duration):
  trip, _ = _trip(
    1,
    status=TripStatus.OUTGOING,
    time_departed=NOW - timedelta(minutes=45),
    average_duration=average_duration,
  )

  result = _assemble_dashboard_trips([trip], [], {}, {}, generated_at=NOW)

  assert result.outgoing[0].overdue is False
  assert result.outgoing[0].average_duration_minutes == (
    float(average_duration) if average_duration is not None else None
  )


def test_incoming_trip_uses_same_overdue_rule_and_live_fields_are_preserved():
  trip, ping = _trip(
    1,
    status=TripStatus.RETURNING,
    time_departed=NOW - timedelta(minutes=30, seconds=6),
    average_duration=Decimal("20"),
  )

  result = _assemble_dashboard_trips([trip], [], {trip.trip_id: ping}, {}, generated_at=NOW)

  assert len(result.incoming) == 1
  incoming = result.incoming[0]
  assert incoming.overdue is True
  assert incoming.average_duration_minutes == 20.0
  assert incoming.elapsed_minutes == 30.1
  assert incoming.trip_id == 1
  assert incoming.plate_number == "ABC1"
  assert incoming.body_number == "B1"
  assert incoming.route_id == 4
  assert incoming.origin_terminal_name == "Ormoc Terminal"
  assert incoming.destination_name == "Albuera"
  assert incoming.eta_minutes is None
  assert incoming.distance_to_terminal_meters == 0
  assert result.attention == []
  assert set(result.model_dump()) == {
    "generated_at", "incoming_distance_meters", "fresh_seconds", "route_counts",
    "outgoing", "incoming", "attention", "recent",
  }
  assert set(incoming.model_dump()) == {
    "trip_id", "plate_number", "body_number", "route_id", "origin_terminal_name",
    "destination_name", "time_departed", "elapsed_minutes", "overdue",
    "average_duration_minutes", "stationary", "eta_minutes", "distance_to_terminal_meters",
  }
  assert "overdue" not in DashboardRecentTrip.model_fields
  assert "average_duration_minutes" not in DashboardRecentTrip.model_fields


def _stationary_pings(*, far_distance_degrees=0.00044, newest_at=NOW - timedelta(minutes=1), oldest_at=None):
  oldest_at = oldest_at or NOW - timedelta(minutes=10)
  return [
    _gps_ping(1, latitude=11.005, recorded_at=oldest_at, gps_log_id=1),
    _gps_ping(1, latitude=11.005 + far_distance_degrees, recorded_at=NOW - timedelta(minutes=5), gps_log_id=2),
    _gps_ping(1, latitude=11.005, recorded_at=newest_at, gps_log_id=3),
  ]


def test_stationary_true_for_fresh_pings_spread_over_ten_minutes_within_about_49_meters():
  pings = _stationary_pings()
  cutoff = NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES)

  assert _is_trip_stationary(pings, False, now=NOW, cutoff=cutoff) is True
  assert STATIONARY_RADIUS_METERS == 50


def test_stationary_false_when_trip_has_open_pause():
  assert _is_trip_stationary(
    _stationary_pings(), True, now=NOW, cutoff=NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES)
  ) is False


def test_stationary_false_when_newest_ping_is_stale():
  pings = _stationary_pings(newest_at=NOW - timedelta(seconds=FRESH_SECONDS + 61))

  assert _is_trip_stationary(
    pings, False, now=NOW, cutoff=NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES)
  ) is False


def test_stationary_false_with_fewer_than_three_window_pings():
  pings = _stationary_pings()[:2]

  assert _is_trip_stationary(
    pings, False, now=NOW, cutoff=NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES)
  ) is False


def test_stationary_false_when_oldest_ping_is_under_nine_minutes_old():
  pings = _stationary_pings(oldest_at=NOW - timedelta(minutes=8))

  assert _is_trip_stationary(
    pings, False, now=NOW, cutoff=NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES)
  ) is False


def test_stationary_false_when_a_ping_is_about_51_meters_from_newest():
  pings = _stationary_pings(far_distance_degrees=0.00046)

  assert _is_trip_stationary(
    pings, False, now=NOW, cutoff=NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES)
  ) is False


def test_stationary_helper_ignores_pings_before_the_supplied_cutoff():
  pings = _stationary_pings()
  pings.append(_gps_ping(
    1,
    latitude=11.01,
    recorded_at=NOW - timedelta(minutes=11),
    gps_log_id=4,
  ))

  assert _is_trip_stationary(
    pings, False, now=NOW, cutoff=NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES)
  ) is True


def test_stationary_helper_ignores_pings_after_the_reference_time():
  pings = _stationary_pings()
  pings.append(_gps_ping(
    1,
    latitude=11.01,
    recorded_at=NOW + timedelta(seconds=1),
    gps_log_id=4,
  ))

  assert _is_trip_stationary(
    pings, False, now=NOW, cutoff=NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES)
  ) is True


def test_stationary_false_when_pings_are_omitted_from_assembly_data():
  trip, _ = _trip(1, status=TripStatus.OUTGOING)

  result = _assemble_dashboard_trips([trip], [], {}, {}, generated_at=NOW)

  assert result.outgoing[0].stationary is False


def test_stationary_false_when_trip_has_no_entry_in_new_data():
  trip, _ = _trip(1, status=TripStatus.OUTGOING)

  result = _assemble_dashboard_trips(
    [trip],
    [],
    {},
    {},
    generated_at=NOW,
    stationary_pings_by_trip={},
    open_pause_trip_ids=set(),
    stationary_cutoff=NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES),
  )

  assert result.outgoing[0].stationary is False


def test_incoming_trip_is_marked_stationary_with_complete_inputs():
  trip, ping = _trip(1, status=TripStatus.RETURNING)
  pings = _stationary_pings()
  cutoff = NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES)

  result = _assemble_dashboard_trips(
    [trip],
    [],
    {trip.trip_id: ping},
    {},
    generated_at=NOW,
    stationary_pings_by_trip={trip.trip_id: pings},
    open_pause_trip_ids=set(),
    stationary_cutoff=cutoff,
  )

  assert result.incoming[0].stationary is True
  assert result.incoming[0].distance_to_terminal_meters == 0


def test_stationary_sql_statements_filter_by_cutoff_trip_and_open_pause():
  cutoff = NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES)
  pings_sql = " ".join(str(_build_stationary_gps_statement([1, 2], cutoff).compile(dialect=postgresql.dialect())).lower().split())
  pauses_sql = " ".join(str(_build_open_pause_statement([1, 2]).compile(dialect=postgresql.dialect())).lower().split())
  pings_params = _build_stationary_gps_statement([1, 2], cutoff).compile(dialect=postgresql.dialect()).params

  assert "gps_logs.recorded_at >=" in pings_sql
  assert "gps_logs.trip_id in" in pings_sql
  assert pings_params["recorded_at_1"] == cutoff
  assert "trip_pause_events.trip_id in" in pauses_sql
  assert "trip_pause_events.resumed_at is null" in pauses_sql


def test_assembly_optional_stationary_inputs_do_not_change_recent_or_route_count_fields():
  live_trip, _ = _trip(1, status=TripStatus.OUTGOING)
  recent_trip, _ = _trip(2, is_complete=True, time_arrived=NOW)

  result = _assemble_dashboard_trips([live_trip], [recent_trip], {}, {}, generated_at=NOW)

  assert result.outgoing[0].stationary is False
  assert result.route_counts[0].model_dump() == {"route_id": 4, "outgoing_count": 1, "returning_count": 0}
  assert set(result.recent[0].model_dump()) == {
    "trip_id", "plate_number", "body_number", "route_id", "origin_terminal_name",
    "destination_name", "time_departed", "time_arrived", "duration_minutes", "auto_ended",
  }


def test_attention_includes_far_returning_overdue_trip_with_fresh_ping_and_distance():
  trip, ping = _trip(1, latitude=10.9973, average_duration=1)

  result = _assemble_dashboard_trips([trip], [], {trip.trip_id: ping}, {}, generated_at=NOW)

  assert result.incoming == []
  assert len(result.attention) == 1
  assert result.attention[0].trip_id == trip.trip_id
  assert result.attention[0].overdue is True
  assert result.attention[0].distance_to_terminal_meters is not None
  assert result.attention[0].distance_to_terminal_meters > INCOMING_DISTANCE_METERS


def test_attention_includes_far_returning_stationary_trip():
  trip, ping = _trip(1, latitude=10.9973, average_duration=60)
  pings = [
    _gps_ping(1, latitude=10.9973, recorded_at=NOW - timedelta(minutes=10), gps_log_id=1),
    _gps_ping(1, latitude=10.9973, recorded_at=NOW - timedelta(minutes=5), gps_log_id=2),
    _gps_ping(1, latitude=10.9973, recorded_at=NOW - timedelta(minutes=1), gps_log_id=3),
  ]

  result = _assemble_dashboard_trips(
    [trip],
    [],
    {trip.trip_id: ping},
    {},
    generated_at=NOW,
    stationary_pings_by_trip={trip.trip_id: pings},
    open_pause_trip_ids=set(),
    stationary_cutoff=NOW - timedelta(minutes=STATIONARY_WINDOW_MINUTES),
  )

  assert result.attention[0].stationary is True
  assert result.attention[0].overdue is False


def test_attention_excludes_non_overdue_non_stationary_trip_but_route_count_keeps_it():
  trip, ping = _trip(1, latitude=10.9973, average_duration=60)

  result = _assemble_dashboard_trips([trip], [], {trip.trip_id: ping}, {}, generated_at=NOW)

  assert result.attention == []
  assert result.route_counts[0].returning_count == 1


@pytest.mark.parametrize("ping_age", [None, FRESH_SECONDS + 1], ids=["no-ping", "stale-ping"])
def test_attention_overdue_trip_without_fresh_ping_has_unknown_distance(ping_age):
  trip, ping = _trip(
    1,
    latitude=10.9973,
    average_duration=1,
    recorded_at=NOW - timedelta(seconds=ping_age) if ping_age is not None else None,
  )
  gps_by_trip = {} if ping_age is None else {trip.trip_id: ping}

  result = _assemble_dashboard_trips([trip], [], gps_by_trip, {}, generated_at=NOW)

  assert len(result.attention) == 1
  assert result.attention[0].overdue is True
  assert result.attention[0].distance_to_terminal_meters is None


def test_attention_does_not_duplicate_fresh_incoming_trip_even_when_overdue():
  trip, ping = _trip(1, average_duration=1)

  result = _assemble_dashboard_trips([trip], [], {trip.trip_id: ping}, {}, generated_at=NOW)

  assert [item.trip_id for item in result.incoming] == [trip.trip_id]
  assert result.attention == []


def test_attention_excludes_outgoing_test_and_completed_trips():
  outgoing, outgoing_ping = _trip(1, status=TripStatus.OUTGOING, average_duration=1)
  test_trip, test_ping = _trip(2, is_test=True, average_duration=1)
  completed, completed_ping = _trip(3, is_complete=True, average_duration=1)

  result = _assemble_dashboard_trips(
    [outgoing, test_trip, completed],
    [],
    {1: outgoing_ping, 2: test_ping, 3: completed_ping},
    {},
    generated_at=NOW,
  )

  assert result.attention == []


def test_attention_orders_by_longest_elapsed_then_trip_id_and_has_expected_fields():
  later_id_tie, _ = _trip(
    8,
    latitude=10.9973,
    average_duration=1,
    time_departed=NOW - timedelta(minutes=30),
  )
  earlier_id_tie, _ = _trip(
    4,
    latitude=10.9973,
    average_duration=1,
    time_departed=NOW - timedelta(minutes=30),
  )
  shorter_elapsed, _ = _trip(
    2,
    latitude=10.9973,
    average_duration=1,
    time_departed=NOW - timedelta(minutes=20),
  )

  result = _assemble_dashboard_trips(
    [shorter_elapsed, later_id_tie, earlier_id_tie], [], {}, {}, generated_at=NOW
  )

  assert [item.trip_id for item in result.attention] == [4, 8, 2]
  assert set(result.attention[0].model_dump()) == {
    "trip_id", "plate_number", "body_number", "route_id", "origin_terminal_name",
    "destination_name", "time_departed", "elapsed_minutes", "overdue",
    "average_duration_minutes", "stationary", "eta_minutes", "distance_to_terminal_meters",
  }


def test_attention_is_empty_when_no_trip_qualifies():
  trip, _ = _trip(1, latitude=10.9973, average_duration=60)

  result = _assemble_dashboard_trips([trip], [], {}, {}, generated_at=NOW)

  assert result.attention == []


def test_recent_trips_are_newest_first_limited_and_show_auto_ended():
  trips = [
    _trip(
      trip_id,
      is_complete=True,
      time_arrived=NOW - timedelta(minutes=trip_id),
      completion_reason="auto" if trip_id == 1 else "driver",
    )[0]
    for trip_id in range(1, RECENT_LIMIT + 3)
  ]

  result = _assemble_dashboard_trips([], trips, {}, {}, generated_at=NOW)

  assert len(result.recent) == RECENT_LIMIT
  assert [trip.trip_id for trip in result.recent] == list(range(1, RECENT_LIMIT + 1))
  assert result.recent[0].auto_ended is True
  assert result.recent[1].auto_ended is False
  assert not hasattr(result.recent[0], "eta_minutes")
  assert not hasattr(result.recent[0], "elapsed_minutes")


def test_sql_builders_exclude_test_trips_select_latest_rows_and_limit_recent():
  live_sql = " ".join(str(_build_live_trips_statement().compile(dialect=postgresql.dialect())).lower().split())
  recent_sql = " ".join(str(_build_recent_trips_statement().compile(dialect=postgresql.dialect())).lower().split())
  gps_sql = " ".join(str(_build_latest_gps_statement([1]).compile(dialect=postgresql.dialect())).lower().split())
  eta_sql = " ".join(str(_build_latest_eta_statement([1]).compile(dialect=postgresql.dialect())).lower().split())

  assert "trips.is_test is false" in live_sql
  assert "trips.is_complete is false" in live_sql
  assert "trips.status in" in live_sql
  assert "trips.is_test is false" in recent_sql
  assert "order by trips.time_arrived desc nulls last, trips.trip_id desc" in recent_sql
  assert f"limit %(param_1)s" in recent_sql
  assert _build_recent_trips_statement().compile(dialect=postgresql.dialect()).params["param_1"] == RECENT_LIMIT
  assert "distinct on (gps_logs.trip_id)" in gps_sql
  assert "order by gps_logs.trip_id, gps_logs.recorded_at desc, gps_logs.gps_log_id desc" in gps_sql
  assert "eta_predictions.failure_reason is null" in eta_sql
  assert "eta_predictions.source != %(source_1)s" in eta_sql
  assert "eta_predictions.predicted_at is not null" in eta_sql
  assert "eta_predictions.predicted_at >= now() - interval '120 seconds'" in eta_sql
  assert "order by eta_predictions.trip_id, eta_predictions.predicted_at desc, eta_predictions.prediction_id desc" in eta_sql


class FakeScalars:
  def __init__(self, rows):
    self.rows = rows

  def unique(self):
    return self

  def all(self):
    return self.rows


class FakeResult:
  def __init__(self, rows):
    self.rows = rows

  def scalars(self):
    return FakeScalars(self.rows)


class FakeSession:
  def __init__(self, batches):
    self.batches = iter(batches)
    self.statements = []

  def execute(self, statement):
    self.statements.append(statement)
    return FakeResult(next(self.batches))


def test_service_batches_reads_and_performs_no_writes_or_commits():
  trip, ping = _trip(1, status=TripStatus.OUTGOING)
  eta = _eta(1, predicted_at=datetime.now(timezone.utc), eta=6.25)
  stationary_pings = _stationary_pings()
  db = FakeSession([[trip], [], [ping], [eta], stationary_pings, []])

  result = get_dashboard_trips(db)

  assert isinstance(result, DashboardTripsResponse)
  assert result.outgoing[0].eta_minutes == 6.25
  assert result.outgoing[0].stationary is False
  assert len(db.statements) == 6
  assert all(statement.is_select for statement in db.statements)


def test_endpoint_requires_admin_role_and_only_depends_on_database_and_admin():
  parameters = signature(read_dashboard_trips).parameters
  assert list(parameters) == ["db", "admin"]
  assert parameters["db"].default.dependency is get_db
  dependency = parameters["admin"].default.dependency
  assert dependency.__name__ == "role_checker"
  with pytest.raises(HTTPException) as error:
    dependency(SimpleNamespace(role=AccountRole.DRIVER))
  assert error.value.status_code == 403
  assert dependency(SimpleNamespace(role=AccountRole.ADMIN)).role == AccountRole.ADMIN


def _detail_trip(
  trip_id=41,
  *,
  status=TripStatus.OUTGOING,
  is_complete=True,
  time_arrived=NOW,
  duration=24.5,
  completion_reason="driver",
):
  trip, _ = _trip(
    trip_id,
    status=status,
    is_complete=is_complete,
    time_arrived=time_arrived,
    duration=duration,
    completion_reason=completion_reason,
  )
  trip.distance_traveled_km = 8.25
  trip.average_speed_km = 20.4
  trip.driver = SimpleNamespace(
    first_name="Ava",
    last_name="Driver",
    driver_id="DRV-0041",
    contact_number="09171234567",
    email="ava@example.test",
    license_num="LIC-0041",
    license_expiry=NOW + timedelta(days=365),
  )
  return trip


def test_trip_detail_returns_requested_fields_and_serializes_status_as_string():
  trip = _detail_trip()
  db = FakeSession([[trip]])

  result = get_dashboard_trip_detail(db, trip.trip_id)
  data = result.model_dump()

  assert set(data) == {
    "trip_id",
    "status",
    "is_complete",
    "time_departed",
    "time_arrived",
    "duration_minutes",
    "distance_traveled_km",
    "average_speed_km",
    "auto_ended",
    "plate_number",
    "body_number",
    "route_id",
    "origin_terminal_name",
    "destination_name",
    "driver_name",
    "driver_code",
    "contact_number",
    "email",
    "license_number",
    "license_expiry",
  }
  assert isinstance(result, DashboardTripDetailResponse)
  assert data["status"] == "outgoing"
  assert isinstance(data["status"], str)
  assert data["is_complete"] is True
  assert data["duration_minutes"] == 24.5
  assert data["distance_traveled_km"] == 8.25
  assert data["average_speed_km"] == 20.4
  assert data["auto_ended"] is False
  assert data["plate_number"] == "ABC41"
  assert data["body_number"] == "B41"
  assert data["route_id"] == 4
  assert data["origin_terminal_name"] == "Ormoc Terminal"
  assert data["destination_name"] == "Albuera"
  assert data["driver_name"] == "Ava Driver"
  assert data["driver_code"] == "DRV-0041"
  assert data["contact_number"] == "09171234567"
  assert data["email"] == "ava@example.test"
  assert data["license_number"] == "LIC-0041"
  assert data["license_expiry"] == NOW + timedelta(days=365)
  assert len(db.statements) == 1
  assert db.statements[0].is_select


def test_trip_detail_in_progress_has_null_arrival_and_duration():
  trip = _detail_trip(is_complete=False, time_arrived=None, duration=None)

  result = get_dashboard_trip_detail(FakeSession([[trip]]), trip.trip_id)

  assert result.time_arrived is None
  assert result.duration_minutes is None


def test_trip_detail_marks_auto_ended_trip():
  trip = _detail_trip(completion_reason="auto")

  result = get_dashboard_trip_detail(FakeSession([[trip]]), trip.trip_id)

  assert result.auto_ended is True


def test_trip_detail_unknown_id_raises_not_found():
  with pytest.raises(HTTPException) as error:
    get_dashboard_trip_detail(FakeSession([[]]), 999)

  assert error.value.status_code == 404
  assert error.value.detail == "Trip not found"


def test_trip_detail_endpoint_requires_admin_role_like_list_endpoint():
  detail_parameters = signature(read_dashboard_trip_detail).parameters
  list_parameters = signature(read_dashboard_trips).parameters
  assert list(detail_parameters) == ["trip_id", "db", "admin"]
  assert detail_parameters["db"].default.dependency is get_db
  detail_dependency = detail_parameters["admin"].default.dependency
  list_dependency = list_parameters["admin"].default.dependency
  assert detail_dependency.__name__ == list_dependency.__name__ == "role_checker"
  with pytest.raises(HTTPException) as error:
    detail_dependency(SimpleNamespace(role=AccountRole.DRIVER))
  assert error.value.status_code == 403
  assert detail_dependency(SimpleNamespace(role=AccountRole.ADMIN)).role == AccountRole.ADMIN
