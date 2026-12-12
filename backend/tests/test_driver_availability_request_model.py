from sqlalchemy import DateTime, Integer, String

from app.database import Base
from app.models import DriverAvailabilityRequest


def test_driver_availability_request_metadata_and_indexes():
  table = Base.metadata.tables["driver_availability_requests"]

  assert DriverAvailabilityRequest.__tablename__ == "driver_availability_requests"
  assert set(table.columns.keys()) == {
    "request_id",
    "driver_id",
    "route_id",
    "status",
    "requested_by",
    "created_at",
    "responded_at",
    "expires_at",
  }
  assert isinstance(table.c.request_id.type, Integer)
  assert table.c.request_id.primary_key is True
  assert table.c.request_id.autoincrement is True
  assert table.c.request_id.nullable is False
  assert isinstance(table.c.driver_id.type, Integer)
  assert table.c.driver_id.nullable is False
  assert next(iter(table.c.driver_id.foreign_keys)).target_fullname == "users.user_id"
  assert isinstance(table.c.route_id.type, Integer)
  assert table.c.route_id.nullable is False
  assert next(iter(table.c.route_id.foreign_keys)).target_fullname == "routes.route_id"
  assert isinstance(table.c.status.type, String)
  assert table.c.status.type.length == 20
  assert table.c.status.nullable is False
  assert str(table.c.status.server_default.arg) == "'pending'"
  assert isinstance(table.c.requested_by.type, Integer)
  assert table.c.requested_by.nullable is False
  assert next(iter(table.c.requested_by.foreign_keys)).target_fullname == "accounts.account_id"
  assert isinstance(table.c.created_at.type, DateTime)
  assert table.c.created_at.type.timezone is True
  assert table.c.created_at.nullable is False
  assert table.c.created_at.server_default is not None
  assert table.c.responded_at.nullable is True
  assert isinstance(table.c.expires_at.type, DateTime)
  assert table.c.expires_at.type.timezone is True
  assert table.c.expires_at.nullable is False

  check = next(
    constraint for constraint in table.constraints
    if constraint.name == "ck_driver_availability_requests_status"
  )
  assert str(check.sqltext) == "status IN ('pending', 'confirmed', 'declined', 'expired')"

  indexes = {index.name: index for index in table.indexes}
  pending_index = indexes["uq_driver_availability_requests_pending_driver"]
  assert [column.name for column in pending_index.columns] == ["driver_id"]
  assert pending_index.unique is True
  assert str(pending_index.dialect_options["postgresql"]["where"]) == "status = 'pending'"

  route_index = indexes["ix_driver_availability_requests_route_status_expires_at"]
  assert [column.name for column in route_index.columns] == ["route_id", "status", "expires_at"]
  assert route_index.unique is False
