import pytest

from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.services.driver_vehicle_availability import get_driver_vehicle_availability


class FakeQuery:
  def __init__(self, user):
    self.user = user

  def options(self, *_options):
    return self

  def filter(self, *_conditions):
    return self

  def first(self):
    return self.user


class FakeSession:
  def __init__(self, user):
    self.user = user

  def query(self, model):
    assert model is User
    return FakeQuery(self.user)


def _user_with_owned_vehicle(verification_status, *, lent_out=False):
  vehicle = Vehicle(
    vehicle_id=11,
    owner_id=1,
    verification_status=verification_status,
    borrower_assignments=[],
  )
  user = User(user_id=1, account_id=101, vehicle=vehicle, borrower_assignments=[])
  if lent_out:
    vehicle.borrower_assignments.append(
      VehicleBorrowerAssignment(vehicle_id=11, borrower_id=2)
    )
  return user


def _status(user):
  account = type("DriverAccount", (), {"account_id": 101})()
  response = get_driver_vehicle_availability(FakeSession(user), account)
  return response.model_dump()


def test_borrower_with_active_assignment_is_available_without_borrower_details():
  borrowed_vehicle = Vehicle(
    vehicle_id=12,
    owner_id=2,
    verification_status="verified",
    borrower_assignments=[],
  )
  user = User(user_id=1, account_id=101, borrower_assignments=[], vehicle=None)
  user.borrower_assignments.append(
    VehicleBorrowerAssignment(vehicle_id=12, borrower_id=1, vehicle=borrowed_vehicle)
  )

  assert _status(user) == {"status": "available"}


def test_verified_owned_vehicle_is_available():
  assert _status(_user_with_owned_vehicle("verified")) == {"status": "available"}


def test_owner_with_lent_out_vehicle_gets_lent_out_status():
  assert _status(_user_with_owned_vehicle("verified", lent_out=True)) == {"status": "lent_out"}


@pytest.mark.parametrize(
  ("verification_status", "expected_status"),
  [
    ("pending", "pending_verification"),
    ("rejected", "rejected_verification"),
  ],
)
def test_unverified_owned_vehicle_status_is_reported(verification_status, expected_status):
  assert _status(_user_with_owned_vehicle(verification_status)) == {"status": expected_status}


def test_driver_without_owned_or_borrowed_vehicle_gets_no_vehicle_status():
  user = User(user_id=1, account_id=101, borrower_assignments=[], vehicle=None)
  assert _status(user) == {"status": "no_vehicle"}


def test_missing_driver_row_gets_no_vehicle_status():
  account = type("DriverAccount", (), {"account_id": 101})()
  response = get_driver_vehicle_availability(FakeSession(None), account)
  assert response.model_dump() == {"status": "no_vehicle"}
