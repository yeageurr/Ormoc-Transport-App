import json
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, Response

from app.enums import VehicleActivityStatus
from app.models.trip import Trip
from app.models.vehicle import Vehicle
from app.routers.commuter import (
  CommuterVehicleDriverResponse,
  CommuterVehicleResponse,
  _format_driver_name,
  _license_expiry_date_in_ph,
  _license_status,
  _mask_license_number,
  get_public_vehicle_driver,
)


class FakeQuery:
  def __init__(self, result):
    self.result = result

  def filter(self, *conditions):
    self.conditions = conditions
    return self

  def options(self, *options):
    self.options_used = options
    return self

  def order_by(self, *ordering):
    self.ordering = ordering
    return self

  def first(self):
    return self.result


class FakeSession:
  def __init__(self, *results):
    self.results = iter(results)
    self.queried_models = []

  def query(self, model):
    self.queried_models.append(model)
    return FakeQuery(next(self.results))


def _vehicle(*, activity_status=VehicleActivityStatus.ON_ROUTE):
  return SimpleNamespace(vehicle_id=17, activity_status=activity_status)


def _driver(
  *,
  first_name="Juan",
  last_name="Domasig",
  license_num="ABC1234567890",
  license_expiry=datetime(2030, 1, 29, 16, 30, tzinfo=timezone.utc),
):
  return SimpleNamespace(
    first_name=first_name,
    last_name=last_name,
    license_num=license_num,
    license_expiry=license_expiry,
  )


def test_license_masking_shows_ends_only_when_at_least_four_characters_are_hidden():
  assert _mask_license_number("123456") == "••••••"
  assert _mask_license_number("1234567") == "•••••••"
  assert _mask_license_number("123456789") == "•••••••••"
  assert _mask_license_number("1234567890") == "123••••890"
  assert _mask_license_number("1234567890123") == "123•••••••123"
  assert _mask_license_number(None) == ""


@pytest.mark.parametrize(
  "first_name,last_name,expected",
  [
    ("  Juan  ", "  Domasig  ", "Juan D."),
    ("  Juan  ", "   ", "Juan"),
  ],
)
def test_driver_name_is_trimmed_and_uses_only_last_initial(first_name, last_name, expected):
  assert _format_driver_name(first_name, last_name) == expected


def test_license_status_is_valid_on_expiry_date_and_expired_the_day_after():
  expiry = date(2030, 1, 29)

  assert _license_status(expiry, expiry) == "valid"
  assert _license_status(expiry, date(2030, 1, 30)) == "expired"


def test_license_expiry_datetime_is_converted_to_ph_calendar_date():
  expiry = datetime(2030, 1, 29, 16, 30, tzinfo=timezone.utc)

  assert _license_expiry_date_in_ph(expiry) == date(2030, 1, 30)


def test_endpoint_returns_limited_profile_and_sets_no_store_header():
  full_license = "ABC1234567890"
  driver = _driver(license_num=full_license)
  trip = SimpleNamespace(driver=driver)
  db = FakeSession(_vehicle(), trip)
  response = Response()

  result = get_public_vehicle_driver(17, response, db)
  data = json.loads(result.model_dump_json())

  assert set(data) == {
    "driver_name", "license_number_masked", "license_expiry", "license_status", "photo_url",
  }
  assert data["driver_name"] == "Juan D."
  assert data["license_number_masked"] == "ABC•••••••890"
  assert data["license_expiry"] == "2030-01-30"
  assert data["photo_url"] is None
  assert full_license not in json.dumps(data)
  assert response.headers["Cache-Control"] == "no-store"
  assert db.queried_models == [Vehicle, Trip]
  assert set(CommuterVehicleDriverResponse.model_fields) == set(data)


@pytest.mark.parametrize(
  "vehicle,trip",
  [
    (None, None),
    (_vehicle(activity_status=VehicleActivityStatus.ACTIVE), None),
    (_vehicle(), SimpleNamespace(driver=None)),
  ],
  ids=["unknown-vehicle", "vehicle-not-on-route", "trip-without-driver"],
)
def test_unavailable_driver_profile_cases_share_the_same_generic_404(vehicle, trip):
  results = [vehicle] if vehicle is None or vehicle.activity_status != VehicleActivityStatus.ON_ROUTE else [vehicle, trip]
  db = FakeSession(*results)

  with pytest.raises(HTTPException) as error:
    get_public_vehicle_driver(17, Response(), db)

  assert error.value.status_code == 404
  assert error.value.detail == "Driver profile not available"
  assert error.value.headers == {"Cache-Control": "no-store"}


def test_live_vehicle_response_fields_remain_unchanged():
  assert set(CommuterVehicleResponse.model_fields) == {
    "vehicle_id", "plate_number", "body_number", "body_color", "vehicle_type",
    "route_id", "route_label", "trip_direction", "heading_to", "trip_started_at",
    "eta_minutes", "source", "model_version", "latitude", "longitude", "speed_kmh",
    "recorded_at",
  }
