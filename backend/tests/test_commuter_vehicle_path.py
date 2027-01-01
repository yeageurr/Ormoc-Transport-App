import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import httpx
import pytest
import fastapi.routing
from fastapi import FastAPI
from sqlalchemy.dialects import postgresql

from app.core.exceptions import register_exception_handlers
from app.database import get_db
from app.enums import VehicleActivityStatus
from app.routers import commuter


class FakeResult:
  def __init__(self, *, scalar=None, rows=()):
    self.scalar = scalar
    self.rows = list(rows)

  def scalar_one_or_none(self):
    return self.scalar

  def all(self):
    return self.rows


class FakeSession:
  def __init__(self, *results):
    self.results = iter(results)
    self.statements = []

  def execute(self, statement):
    self.statements.append(statement)
    return next(self.results)


@pytest.fixture(autouse=True)
def inline_sync_route_dispatch(monkeypatch):
  """Keep fake-only ASGI tests independent of this runtime's stuck threadpool."""
  async def call_inline(function, *args, **kwargs):
    return function(*args, **kwargs)

  monkeypatch.setattr(fastapi.routing, "run_in_threadpool", call_inline)


def _app_for(db: FakeSession) -> FastAPI:
  app = FastAPI()
  register_exception_handlers(app)
  app.include_router(commuter.router, prefix="/public")

  async def override_db():
    return db

  app.dependency_overrides[get_db] = override_db
  return app


def _get_path(db: FakeSession, vehicle_id: int = 17) -> httpx.Response:
  async def request():
    async with httpx.AsyncClient(
      transport=httpx.ASGITransport(app=_app_for(db)),
      base_url="http://test",
    ) as client:
      return await client.get(f"/public/vehicles/{vehicle_id}/path")

  return asyncio.run(request())


@pytest.mark.parametrize(
  "vehicle_status,trip_id",
  [
    (None, None),
    (VehicleActivityStatus.ACTIVE, None),
    (VehicleActivityStatus.ON_ROUTE, None),
  ],
  ids=["unknown-vehicle", "vehicle-not-on-route", "no-incomplete-trip"],
)
def test_path_unavailable_cases_return_identical_404_bodies(vehicle_status, trip_id):
  results = [FakeResult(scalar=vehicle_status)]
  if vehicle_status == VehicleActivityStatus.ON_ROUTE:
    results.append(FakeResult(scalar=trip_id))
  db = FakeSession(*results)

  response = _get_path(db)

  assert response.status_code == 404
  assert response.json() == {
    "error": {
      "code": 404,
      "message": "Vehicle path not available",
      "details": None,
    }
  }


def test_live_trip_without_driver_dependency_and_without_pings_returns_empty_path():
  db = FakeSession(
    FakeResult(scalar=VehicleActivityStatus.ON_ROUTE),
    FakeResult(scalar=31),
    FakeResult(rows=[]),
  )

  response = _get_path(db)

  assert response.status_code == 200
  assert response.json() == {"points": []}
  assert response.headers["cache-control"] == "no-store"
  assert len(db.statements) == 3


def test_path_route_returns_ordered_points_with_only_public_numeric_fields():
  recorded_at = datetime(2027, 1, 1, tzinfo=timezone.utc)
  db = FakeSession(
    FakeResult(scalar=VehicleActivityStatus.ON_ROUTE),
    FakeResult(scalar=31),
    FakeResult(rows=[
      SimpleNamespace(
        latitude=Decimal("11.000001"),
        longitude=Decimal("124.000001"),
        recorded_at=recorded_at,
      ),
      SimpleNamespace(
        latitude=Decimal("11.000002"),
        longitude=Decimal("124.000002"),
        recorded_at=recorded_at + timedelta(seconds=5),
      ),
    ]),
  )

  response = _get_path(db)
  body = response.json()

  assert response.status_code == 200
  assert response.headers["cache-control"] == "no-store"
  assert len(body["points"]) == 2
  assert [point["recorded_at"] for point in body["points"]] == [
    recorded_at.isoformat().replace("+00:00", "Z"),
    (recorded_at + timedelta(seconds=5)).isoformat().replace("+00:00", "Z"),
  ]
  assert all(set(point) == {"latitude", "longitude", "recorded_at"} for point in body["points"])
  assert body["points"][0]["latitude"] == pytest.approx(11.000001)
  assert body["points"][0]["longitude"] == pytest.approx(124.000001)
  assert isinstance(body["points"][0]["latitude"], (int, float))
  assert isinstance(body["points"][0]["longitude"], (int, float))
  assert not isinstance(body["points"][0]["latitude"], bool)
  assert not isinstance(body["points"][0]["longitude"], bool)
  assert "trip_id" not in body
  assert "gps_log_id" not in response.text
  assert "speed_kmh" not in response.text
  assert "accuracy_meters" not in response.text


@pytest.mark.parametrize("count", [0, 1, 999, 1000, 1001, 20000])
def test_thinning_caps_path_evenly_without_duplicates_and_keeps_endpoints(count):
  start = datetime(2027, 1, 1, tzinfo=timezone.utc)
  points = [
    commuter.PublicVehiclePathPoint(
      latitude=float(index),
      longitude=float(-index),
      recorded_at=start + timedelta(seconds=index),
    )
    for index in range(count)
  ]

  thinned = commuter._thin_public_vehicle_path(points)

  expected_count = min(count, commuter.MAX_PUBLIC_VEHICLE_PATH_POINTS)
  assert len(thinned) == expected_count
  assert len({point.recorded_at for point in thinned}) == expected_count
  assert all(left.recorded_at < right.recorded_at for left, right in zip(thinned, thinned[1:]))
  if points:
    assert thinned[0] is points[0]
    assert thinned[-1] is points[-1]


def test_path_route_thins_more_than_one_thousand_points_and_keeps_both_ends():
  recorded_at = datetime(2027, 1, 1, tzinfo=timezone.utc)
  rows = [
    SimpleNamespace(
      latitude=Decimal(index) / Decimal("100000"),
      longitude=Decimal(index) / Decimal("100000") + Decimal("124"),
      recorded_at=recorded_at + timedelta(seconds=index),
    )
    for index in range(1001)
  ]
  db = FakeSession(
    FakeResult(scalar=VehicleActivityStatus.ON_ROUTE),
    FakeResult(scalar=31),
    FakeResult(rows=rows),
  )

  response = _get_path(db)
  points = response.json()["points"]

  assert response.status_code == 200
  assert len(points) == commuter.MAX_PUBLIC_VEHICLE_PATH_POINTS
  assert len({point["recorded_at"] for point in points}) == len(points)
  assert points[0]["recorded_at"] == recorded_at.isoformat().replace("+00:00", "Z")
  assert points[-1]["recorded_at"] == (recorded_at + timedelta(seconds=1000)).isoformat().replace("+00:00", "Z")
  assert all(left["recorded_at"] < right["recorded_at"] for left, right in zip(points, points[1:]))


def test_path_query_builders_compile_to_trip_scoped_ordered_postgresql_sql():
  trip_sql = " ".join(str(
    commuter._public_vehicle_path_trip_statement(17).compile(dialect=postgresql.dialect())
  ).split())
  points_statement = commuter._public_vehicle_path_points_statement(31)
  points_sql = " ".join(str(points_statement.compile(dialect=postgresql.dialect())).split())

  assert "SELECT trips.trip_id FROM trips" in trip_sql
  assert "trips.vehicle_id = %(vehicle_id_1)s" in trip_sql
  assert "trips.is_complete IS false" in trip_sql
  assert "ORDER BY trips.time_departed DESC" in trip_sql
  assert "LIMIT" in trip_sql

  assert "SELECT gps_logs.latitude, gps_logs.longitude, gps_logs.recorded_at FROM gps_logs" in points_sql
  assert "WHERE gps_logs.trip_id = %(trip_id_1)s" in points_sql
  assert "ORDER BY gps_logs.recorded_at ASC, gps_logs.gps_log_id ASC" in points_sql
  assert "LIMIT" not in points_sql
  assert points_statement.compile(dialect=postgresql.dialect()).params == {"trip_id_1": 31}
