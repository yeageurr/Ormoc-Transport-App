from sqlalchemy import DateTime, Integer, String

from app.database import Base
from app.models.user import User
from app.schemas.user import DriverApplicationStatusResponse


def test_user_application_status_columns_and_constraints():
  table = Base.metadata.tables["users"]

  assert User.__tablename__ == "users"
  assert {
    "application_status",
    "reviewed_by",
    "reviewed_at",
    "rejection_reason",
    "profile_photo_path",
    "license_photo_path",
    "selfie_photo_path",
  }.issubset(table.columns.keys())

  assert isinstance(table.c.application_status.type, String)
  assert table.c.application_status.type.length == 20
  assert table.c.application_status.nullable is False
  assert table.c.application_status.default is None
  assert table.c.application_status.server_default is None

  assert isinstance(table.c.reviewed_by.type, Integer)
  assert table.c.reviewed_by.nullable is True
  reviewed_by_fk = next(iter(table.c.reviewed_by.foreign_keys))
  assert reviewed_by_fk.target_fullname == "accounts.account_id"
  assert reviewed_by_fk.ondelete is None

  assert isinstance(table.c.reviewed_at.type, DateTime)
  assert table.c.reviewed_at.type.timezone is True
  assert table.c.reviewed_at.nullable is True

  for column_name in ("profile_photo_path", "license_photo_path", "selfie_photo_path"):
    column = table.c[column_name]
    assert isinstance(column.type, String)
    assert column.type.length == 255
    assert column.nullable is True

  rejection_reason = table.c.rejection_reason
  assert isinstance(rejection_reason.type, String)
  assert rejection_reason.type.length == 500
  assert rejection_reason.nullable is True

  check = next(
    constraint for constraint in table.constraints
    if constraint.name == "ck_users_application_status"
  )
  assert str(check.sqltext) == "application_status IN ('pending','approved','rejected')"


def test_driver_application_status_response_exposes_selfie_presence_only():
  assert DriverApplicationStatusResponse.model_fields["has_selfie"].annotation is bool
  response = DriverApplicationStatusResponse(
    application_status="rejected",
    has_selfie=True,
    submitted_at=None,
    rejection_reason="Please resubmit.",
    followup_available_at=None,
    followup_cooldown_until=None,
    can_follow_up=False,
    server_time="2026-12-17T08:00:00Z",
    first_name=None,
    last_name=None,
    contact_number=None,
    email=None,
    license_num=None,
    license_expiry=None,
    username=None,
  )
  response_data = response.model_dump()
  assert response_data["has_selfie"] is True
  assert "selfie_photo_path" not in response_data
