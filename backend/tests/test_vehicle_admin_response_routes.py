import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from app.core.exceptions import register_exception_handlers
from app.core.permissions import get_current_account
from app.database import get_db
from app.enums import AccountRole, AccountStatus, VehicleActivityStatus, VehicleCondition
from app.routers.vehicles import router as vehicles_router


def _request(app, method, path):
  async def send():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test.local") as client:
      return await client.request(method, path)

  import fastapi.dependencies.utils
  import fastapi.routing
  import starlette.concurrency

  async def run_sync_inline(function, *args, **kwargs):
    return function(*args, **kwargs)

  modules = (fastapi.dependencies.utils, fastapi.routing, starlette.concurrency)
  originals = [(module, module.run_in_threadpool) for module in modules]
  try:
    for module in modules:
      module.run_in_threadpool = run_sync_inline
    return asyncio.run(send())
  finally:
    for module, original in originals:
      module.run_in_threadpool = original


NOW = datetime(2026, 12, 20, 4, 0, tzinfo=timezone.utc)
ADMIN = SimpleNamespace(account_id=900, role=AccountRole.ADMIN, status=AccountStatus.ACTIVE)


def _person(user_id, role=AccountRole.DRIVER):
  return SimpleNamespace(
    user_id=user_id,
    driver_id=f"DRV-{user_id:04d}",
    first_name="Juan",
    last_name="Dela Cruz",
    contact_number="09171234567",
    account=SimpleNamespace(role=role, status=AccountStatus.ACTIVE),
  )


def _vehicle(vehicle_id, verification_status, *, borrowed=False):
  owner = _person(vehicle_id + 100)
  assignments = []
  if borrowed:
    borrower = _person(vehicle_id + 200)
    assignments = [SimpleNamespace(borrower=borrower, borrower_id=borrower.user_id)]
  rejected = verification_status == "rejected"
  return SimpleNamespace(
    vehicle_id=vehicle_id,
    owner_id=owner.user_id,
    owner=owner,
    plate_number=f"ABC{vehicle_id}",
    body_number=f"BODY{vehicle_id}",
    body_color="#123ABC",
    vehicle_type="jeepney",
    condition=VehicleCondition.NEW,
    activity_status=VehicleActivityStatus.ACTIVE,
    is_registered=verification_status == "verified",
    registry_expiration=NOW,
    created_on=NOW,
    updated_on=None,
    verification_status=verification_status,
    rejection_reason="Document details are unclear." if rejected else None,
    reviewed_at=NOW if verification_status != "pending" else None,
    reviewed_by=ADMIN.account_id if verification_status != "pending" else None,
    is_listed_for_borrow=False,
    registration_doc_path="private/vehicle/document.png",
    borrower_assignments=assignments,
    borrower_ids=[assignment.borrower_id for assignment in assignments],
    borrower_id=assignments[0].borrower_id if assignments else None,
  )


class FakeVehicleQuery:
  def __init__(self, rows):
    self.rows = rows
    self.vehicle_id = None

  def options(self, *_args, **_kwargs):
    return self

  def order_by(self, *_args):
    return self

  def filter(self, condition):
    self.vehicle_id = getattr(condition.right, "value", None)
    return self

  def all(self):
    return self.rows

  def first(self):
    return next((row for row in self.rows if row.vehicle_id == self.vehicle_id), None)


class FakeVehicleSession:
  def __init__(self, rows):
    self.rows = rows

  def query(self, _model):
    return FakeVehicleQuery(self.rows)


@pytest.fixture
def vehicle_admin_client():
  app = FastAPI()
  app.include_router(vehicles_router, prefix="/vehicles")
  register_exception_handlers(app)
  rows = [
    _vehicle(51, "pending"),
    _vehicle(52, "verified"),
    _vehicle(53, "rejected"),
    _vehicle(54, "verified", borrowed=True),
  ]
  app.dependency_overrides[get_db] = lambda: FakeVehicleSession(rows)
  app.dependency_overrides[get_current_account] = lambda: ADMIN
  yield app, rows
  app.dependency_overrides.clear()


@pytest.mark.parametrize("verification_status", ["pending", "verified", "rejected", "borrowed"])
@pytest.mark.parametrize("route_kind", ["list", "detail"])
def test_admin_vehicle_responses_include_all_required_review_fields(
  vehicle_admin_client, verification_status, route_kind
):
  client, rows = vehicle_admin_client
  vehicle = next(
    row for row in rows
    if (row.borrower_assignments and verification_status == "borrowed")
    or (not row.borrower_assignments and row.verification_status == verification_status)
  )
  path = "/vehicles" if route_kind == "list" else f"/vehicles/{vehicle.vehicle_id}"
  response = _request(client, "GET", path)
  assert response.status_code == 200
  values = response.json()
  item = next(row for row in values if row["vehicle_id"] == vehicle.vehicle_id) if route_kind == "list" else values
  assert {
    "verification_status",
    "rejection_reason",
    "reviewed_at",
    "is_listed_for_borrow",
  } <= set(item)
  assert item["verification_status"] == vehicle.verification_status
  assert item["rejection_reason"] == vehicle.rejection_reason
  assert item["reviewed_at"] == (NOW.isoformat().replace("+00:00", "Z") if vehicle.reviewed_at else None)
  assert item["is_listed_for_borrow"] is False
  if verification_status == "rejected":
    assert item["rejection_reason"] == "Document details are unclear."
    assert item["reviewed_at"] is not None
  if verification_status == "borrowed":
    assert item["borrower_ids"] == [vehicle.borrower_id]
