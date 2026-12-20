from datetime import datetime, timezone
from io import BytesIO
from types import SimpleNamespace

import pytest
import requests
from fastapi import HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.dialects import postgresql

from app.enums import AccountRole, AuditAction
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.routers.vehicles import (
  get_vehicle_registration_document,
  register_my_vehicle,
  router as vehicle_router,
)
from app.core.exceptions import DriverApplicationGateError
from app.core.permissions import require_approved_driver, require_admin_or_approved_driver
from app.schemas.vehicle_registration import (
  VehicleRegistrationDocumentResponse,
  VehicleRegistrationResponse,
  VehicleRegistrationStatusResponse,
)
from app.services import vehicle_document_storage
from app.services.vehicle_registration import (
  MAX_DOCUMENT_BYTES,
  _build_resubmit_statement,
  get_my_vehicle_registration,
  read_and_validate_document,
  register_vehicle_for_driver,
  resubmit_vehicle_registration,
)


JPEG = b"\xff\xd8\xff" + b"jpeg-data"
PNG = b"\x89PNG\r\n\x1a\n" + b"png-data"


def _upload(data: bytes, *, filename: str = "client-name.exe", content_type: str = "text/plain"):
  from starlette.datastructures import Headers

  return UploadFile(
    file=BytesIO(data),
    filename=filename,
    headers=Headers({"content-type": content_type}),
  )


class _Response:
  def __init__(self, payload=None, error=None):
    self.payload = payload
    self.error = error

  def raise_for_status(self):
    if self.error:
      raise self.error

  def json(self):
    return self.payload


def test_storage_upload_uses_private_headers_timeout_and_opaque_path(monkeypatch):
  monkeypatch.setenv("SUPABASE_URL", "https://storage.example")
  monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "very-secret-key")
  monkeypatch.setenv("SUPABASE_STORAGE_BUCKET", "private-docs")
  calls = []

  def post(url, **kwargs):
    calls.append((url, kwargs))
    return _Response()

  monkeypatch.setattr(vehicle_document_storage.requests, "post", post)
  vehicle_document_storage.upload_object("vehicles/17/a1b2.jpg", JPEG, "image/jpeg")

  url, kwargs = calls[0]
  assert url == "https://storage.example/storage/v1/object/private-docs/vehicles/17/a1b2.jpg"
  assert kwargs["timeout"] == 10
  assert kwargs["data"] == JPEG
  assert kwargs["headers"]["Content-Type"] == "image/jpeg"
  assert kwargs["headers"]["x-upsert"] == "false"
  assert set(kwargs["headers"]) == {"Authorization", "apikey", "Content-Type", "x-upsert"}
  assert kwargs["headers"]["Authorization"] == "Bearer very-secret-key"
  assert kwargs["headers"]["apikey"] == "very-secret-key"


def test_storage_signed_url_shapes_relative_response_and_delete_path(monkeypatch):
  monkeypatch.setenv("SUPABASE_URL", "https://storage.example")
  monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "secret")
  monkeypatch.delenv("SUPABASE_STORAGE_BUCKET", raising=False)
  post_calls = []
  delete_calls = []

  def post(url, **kwargs):
    post_calls.append((url, kwargs))
    return _Response({"signedURL": "/object/sign/vehicle-documents/vehicles/17/doc.png?token=signed"})

  def delete(url, **kwargs):
    delete_calls.append((url, kwargs))
    return _Response()

  monkeypatch.setattr(vehicle_document_storage.requests, "post", post)
  monkeypatch.setattr(vehicle_document_storage.requests, "delete", delete)
  signed_url = vehicle_document_storage.create_signed_url("vehicles/17/doc.png")
  vehicle_document_storage.delete_object("vehicles/17/doc.png")

  assert signed_url == (
    "https://storage.example/storage/v1/object/sign/vehicle-documents/"
    "vehicles/17/doc.png?token=signed"
  )
  assert post_calls[0][0] == (
    "https://storage.example/storage/v1/object/sign/vehicle-documents/vehicles/17/doc.png"
  )
  assert post_calls[0][1]["json"] == {"expiresIn": 300}
  assert post_calls[0][1]["timeout"] == 10
  assert delete_calls[0][0] == (
    "https://storage.example/storage/v1/object/vehicle-documents/vehicles/17/doc.png"
  )
  assert delete_calls[0][1]["timeout"] == 10


@pytest.mark.parametrize("operation", ["upload", "sign", "delete"])
def test_storage_failures_and_timeout_are_sanitized(monkeypatch, caplog, operation):
  monkeypatch.setenv("SUPABASE_URL", "https://storage.example")
  monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "credential-secret")
  monkeypatch.setattr(
    vehicle_document_storage.requests,
    "post",
    lambda *args, **kwargs: _Response(error=requests.Timeout("secret path and token")),
  )
  monkeypatch.setattr(
    vehicle_document_storage.requests,
    "delete",
    lambda *args, **kwargs: _Response(error=requests.Timeout("secret path and token")),
  )

  with pytest.raises(vehicle_document_storage.StorageError) as raised:
    if operation == "upload":
      vehicle_document_storage.upload_object("private/path", JPEG, "image/jpeg")
    elif operation == "sign":
      vehicle_document_storage.create_signed_url("private/path")
    else:
      vehicle_document_storage.delete_object("private/path")

  assert "credential-secret" not in str(raised.value)
  assert "secret path" not in str(raised.value)
  assert "private/path" not in str(raised.value)
  assert "credential-secret" not in caplog.text
  assert "private/path" not in caplog.text


def test_storage_missing_configuration_is_sanitized(monkeypatch):
  monkeypatch.delenv("SUPABASE_URL", raising=False)
  monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
  with pytest.raises(vehicle_document_storage.StorageError) as raised:
    vehicle_document_storage.upload_object("private/path", JPEG, "image/jpeg")
  assert str(raised.value) == "Document storage is unavailable."
  assert "private/path" not in str(raised.value)


def test_document_magic_bytes_ignore_filename_and_client_content_type():
  data, content_type, extension = read_and_validate_document(
    _upload(JPEG, filename="../../looks-like.pdf", content_type="application/pdf")
  )
  assert data == JPEG
  assert content_type == "image/jpeg"
  assert extension == "jpg"

  data, content_type, extension = read_and_validate_document(
    _upload(PNG, filename="actually.jpg", content_type="image/jpeg")
  )
  assert data == PNG
  assert content_type == "image/png"
  assert extension == "png"


def test_document_exact_size_is_accepted_and_one_byte_over_is_rejected():
  accepted = b"\xff\xd8\xff" + b"x" * (MAX_DOCUMENT_BYTES - 3)
  assert len(read_and_validate_document(_upload(accepted))[0]) == MAX_DOCUMENT_BYTES

  oversized = accepted + b"x"
  with pytest.raises(HTTPException) as raised:
    read_and_validate_document(_upload(oversized))
  assert raised.value.status_code == 413
  assert raised.value.detail == "File is too large. Maximum size is 5 MB."


@pytest.mark.parametrize(
  ("data", "message"),
  [(b"", "Document file must not be empty."), (b"not-an-image", "Document must be a JPEG or PNG file.")],
)
def test_document_empty_or_wrong_magic_bytes_report_document_field(data, message):
  with pytest.raises(RequestValidationError) as raised:
    read_and_validate_document(_upload(data))
  assert raised.value.errors()[0]["loc"] == ("body", "document")
  assert raised.value.errors()[0]["msg"] == message


@pytest.mark.parametrize("verification_status", ["pending", "rejected"])
def test_unverified_owned_vehicle_is_not_active(verification_status):
  vehicle = SimpleNamespace(verification_status=verification_status, borrower_assignments=[])
  driver = SimpleNamespace(vehicle=vehicle, borrower_assignments=[])
  assert User.active_vehicle.fget(driver) is None


def test_verified_owned_vehicle_and_borrowed_vehicle_keep_active_behavior():
  verified = SimpleNamespace(verification_status="verified", borrower_assignments=[])
  driver = SimpleNamespace(vehicle=verified, borrower_assignments=[])
  assert User.active_vehicle.fget(driver) is verified

  borrowed = SimpleNamespace(verification_status="pending", borrower_assignments=[])
  borrowed_driver = SimpleNamespace(
    vehicle=SimpleNamespace(verification_status="rejected", borrower_assignments=[]),
    borrower_assignments=[SimpleNamespace(vehicle=borrowed)],
  )
  assert User.active_vehicle.fget(borrowed_driver) is borrowed


class _FakeResult:
  def __init__(self, value):
    self.value = value

  def scalar_one_or_none(self):
    return self.value


class _FakeQuery:
  def __init__(self, db, entity):
    self.db = db
    self.entity = entity
    self.filters = []
    self.locked = False
    self.joined = False

  def filter(self, *filters):
    self.filters.extend(filters)
    return self

  def with_for_update(self):
    self.locked = True
    self.db.row_lock_requested = True
    return self

  def join(self, *args, **kwargs):
    self.joined = True
    return self

  def _filter_values(self):
    values = {}
    for clause in self.filters:
      left = getattr(clause, "left", None)
      right = getattr(clause, "right", None)
      key = getattr(left, "key", None)
      if key is not None:
        values[key] = getattr(right, "value", None)
    return values

  def _field_conditions(self):
    conditions = []
    for clause in self.filters:
      left = getattr(clause, "left", None)
      right = getattr(clause, "right", None)
      function_name = getattr(left, "name", None)
      if function_name == "upper":
        column = next(iter(left.clauses))
        key = column.key
        upper = True
      else:
        key = getattr(left, "key", None)
        upper = False
      if key is not None:
        operator_name = getattr(clause.operator, "__name__", "")
        conditions.append((key, operator_name, getattr(right, "value", None), upper))
    return conditions

  def first(self):
    if self.entity is User:
      return self.db.driver
    if self.entity is VehicleBorrowerAssignment:
      return self.db.borrower_assignment
    values = self._filter_values()
    if self.entity is Vehicle.vehicle_id:
      if self.joined:
        return (values.get("vehicle_id"),) if self.db.owner_matches else None
      if "owner_id" in values:
        return None
      return None
    if self.entity is Vehicle:
      if "owner_id" in values:
        return self.db.vehicle
      conditions = self._field_conditions()
      if any(key in ("plate_number", "body_number") for key, _, _, _ in conditions):
        candidates = list(self.db.existing_vehicles)
        if self.db.vehicle is not None:
          candidates.append(self.db.vehicle)
        for candidate in candidates:
          matches = True
          for key, operator_name, expected, upper in conditions:
            actual = getattr(candidate, key, None)
            if upper and isinstance(actual, str):
              actual = actual.upper()
            if operator_name == "ne" and actual == expected:
              matches = False
              break
            if operator_name == "eq" and actual != expected:
              matches = False
              break
          if matches:
            return candidate
        for key, operator_name, _, _ in conditions:
          if operator_name == "eq" and key in self.db.duplicate_fields:
            return object()
        return None
      if "vehicle_id" in values:
        return self.db.vehicle
    return None

  def count(self):
    return self.db.owned_count


class _FakeSession:
  def __init__(self, *, vehicle=None, existing_vehicles=(), duplicate_fields=(), owned_count=0, borrower_assignment=None):
    self.driver = SimpleNamespace(user_id=7, account_id=30)
    self.vehicle = vehicle
    self.existing_vehicles = list(existing_vehicles)
    self.duplicate_fields = set(duplicate_fields)
    self.owned_count = owned_count
    self.borrower_assignment = borrower_assignment
    self.owner_matches = False
    self.added = []
    self.persisted = []
    self.events = []
    self.row_lock_requested = False
    self.flush_error = False
    self.duplicate_after_flush_error = None
    self.commit_error = False
    self.claim_result = 88
    self._next_vehicle_id = 88

  def query(self, entity):
    return _FakeQuery(self, entity)

  def add(self, item):
    self.added.append(item)

  def flush(self):
    if self.flush_error:
      if self.duplicate_after_flush_error:
        self.duplicate_fields.add(self.duplicate_after_flush_error)
      raise IntegrityError("insert", {}, Exception("duplicate"))
    for item in self.added:
      if isinstance(item, Vehicle) and item.vehicle_id is None:
        item.vehicle_id = self._next_vehicle_id

  def execute(self, statement):
    self.events.append(("execute", statement))
    return _FakeResult(self.claim_result)

  def commit(self):
    self.events.append(("commit",))
    if self.commit_error:
      raise RuntimeError("commit failed")
    self.persisted = list(self.added)

  def rollback(self):
    self.events.append(("rollback",))


def _registration_arguments(document=None):
  return {
    "plate_number": " ab123 ",
    "body_number": " body-7 ",
    "body_color": "#1D9E75",
    "vehicle_type": " Minibus ",
    "registry_expiration": "2030-01-29",
    "document": document or _upload(JPEG),
  }


def test_register_vehicle_success_stores_private_path_and_static_audit(monkeypatch):
  uploaded = []
  monkeypatch.setattr(
    vehicle_document_storage,
    "upload_object",
    lambda path, content, content_type: uploaded.append((path, content_type)),
  )
  db = _FakeSession()
  account = Account(account_id=30, role=AccountRole.DRIVER)
  result = register_my_vehicle(**_registration_arguments(), db=db, driver_account=account)

  assert isinstance(result, VehicleRegistrationResponse)
  assert result.model_dump() == {"vehicle_id": 88, "verification_status": "pending"}
  assert db.row_lock_requested is True
  vehicle = next(item for item in db.added if isinstance(item, Vehicle))
  assert vehicle.owner_id == 7
  assert vehicle.plate_number == "AB123"
  assert vehicle.body_number == "BODY-7"
  assert vehicle.is_registered is False
  assert vehicle.verification_status == "pending"
  assert vehicle.registration_doc_path.startswith("vehicles/88/")
  assert vehicle.registration_doc_path.endswith(".jpg")
  assert "registration_doc_path" not in result.model_dump()
  assert uploaded == [(vehicle.registration_doc_path, "image/jpeg")]
  audit = next(item for item in db.added if isinstance(item, AuditLog))
  assert audit.actor_id == 30 and audit.actor_type == "account"
  assert audit.action == AuditAction.CREATE
  assert audit.target_table == "vehicles" and audit.target_id == 88
  assert audit.details == "Vehicle registration submitted"
  assert audit.context == {"account_id": 30, "vehicle_id": 88}
  assert len(db.persisted) == 2
  assert db.events[-1] == ("commit",)


@pytest.mark.parametrize(
  ("field", "message"),
  [
    ("plate_number", "plate_number is already registered."),
    ("body_number", "body_number is already registered."),
  ],
)
def test_register_vehicle_duplicate_fields_return_conflict(field, message):
  db = _FakeSession(duplicate_fields={field})
  with pytest.raises(HTTPException) as raised:
    register_vehicle_for_driver(db, Account(account_id=30, role=AccountRole.DRIVER), **_registration_arguments())
  assert raised.value.status_code == 409
  assert raised.value.detail == message
  assert not any(isinstance(item, Vehicle) for item in db.added)


@pytest.mark.parametrize(
  ("field", "incoming", "existing"),
  [
    ("plate_number", "abc 123", "ABC 123"),
    ("body_number", "a12", "A12"),
    ("body_number", "a12", "a12"),
  ],
)
def test_vehicle_identity_duplicates_ignore_case(field, incoming, existing):
  db = _FakeSession(
    existing_vehicles=[
      SimpleNamespace(
        vehicle_id=123,
        plate_number=existing if field == "plate_number" else "OTHER",
        body_number=existing if field == "body_number" else "OTHER",
      )
    ]
  )
  args = _registration_arguments()
  args[field] = incoming
  with pytest.raises(HTTPException) as raised:
    register_vehicle_for_driver(db, Account(account_id=30), **args)
  assert raised.value.status_code == 409
  assert raised.value.detail == f"{field} is already registered."


def test_resubmit_case_only_plate_change_excludes_its_own_vehicle(monkeypatch):
  vehicle = _rejected_vehicle()
  db = _FakeSession(vehicle=vehicle, existing_vehicles=[vehicle])
  monkeypatch.setattr(vehicle_document_storage, "upload_object", lambda *args: None)
  result = resubmit_vehicle_registration(
    db,
    Account(account_id=30),
    plate_number=vehicle.plate_number.lower(),
    body_number=None,
    body_color=None,
    vehicle_type=None,
    registry_expiration=None,
    document=None,
  )
  assert result.model_dump() == {"vehicle_id": 88, "verification_status": "pending"}
  statement = next(item[1] for item in db.events if item[0] == "execute")
  compiled = str(statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
  assert "vehicles.verification_status = 'rejected'" in compiled
  assert "plate_number=" not in compiled


def test_register_vehicle_integrity_error_rechecks_duplicate(monkeypatch):
  db = _FakeSession()
  db.flush_error = True
  db.duplicate_after_flush_error = "plate_number"
  monkeypatch.setattr(vehicle_document_storage, "upload_object", lambda *args: pytest.fail("must not upload"))
  with pytest.raises(HTTPException) as raised:
    register_vehicle_for_driver(db, Account(account_id=30), **_registration_arguments())
  assert raised.value.status_code == 409
  assert raised.value.detail == "plate_number is already registered."
  assert any(event[0] == "rollback" for event in db.events)


@pytest.mark.parametrize(
  ("db", "status_code", "message"),
  [
    (_FakeSession(owned_count=1), 409, "You already have a registered vehicle."),
    (
      _FakeSession(borrower_assignment=object()),
      409,
      "Return your borrowed vehicle before registering your own.",
    ),
  ],
)
def test_register_vehicle_refuses_existing_owner_or_borrower(db, status_code, message):
  with pytest.raises(HTTPException) as raised:
    register_vehicle_for_driver(db, Account(account_id=30), **_registration_arguments())
  assert raised.value.status_code == status_code
  assert raised.value.detail == message


@pytest.mark.parametrize(
  ("field", "value", "message"),
  [
    ("registry_expiration", "2000-01-01", "Registration expiry cannot be before today in the Philippines."),
    ("body_color", "blue", "body_color must be a valid hex color, e.g. #1D9E75"),
  ],
)
def test_register_vehicle_validates_expiry_and_color(field, value, message):
  args = _registration_arguments()
  args[field] = value
  with pytest.raises(RequestValidationError) as raised:
    register_vehicle_for_driver(_FakeSession(), Account(account_id=30), **args)
  assert raised.value.errors()[0]["loc"] == ("body", field)
  assert message in raised.value.errors()[0]["msg"]


def test_register_vehicle_storage_failure_rolls_back_without_a_row(monkeypatch):
  monkeypatch.setattr(
    vehicle_document_storage,
    "upload_object",
    lambda *args: (_ for _ in ()).throw(vehicle_document_storage.StorageError()),
  )
  db = _FakeSession()
  with pytest.raises(HTTPException) as raised:
    register_vehicle_for_driver(db, Account(account_id=30), **_registration_arguments())
  assert raised.value.status_code == 503
  assert raised.value.detail == "Document storage is unavailable."
  assert not any(event[0] == "commit" for event in db.events)
  assert any(event[0] == "rollback" for event in db.events)
  assert db.persisted == []


def test_register_vehicle_commit_failure_rolls_back_and_deletes_uploaded_object(monkeypatch):
  db = _FakeSession()
  db.commit_error = True
  uploaded = []
  deleted = []
  monkeypatch.setattr(vehicle_document_storage, "upload_object", lambda path, *args: uploaded.append(path))
  monkeypatch.setattr(vehicle_document_storage, "delete_object", lambda path: deleted.append(path))
  with pytest.raises(RuntimeError, match="commit failed"):
    register_vehicle_for_driver(db, Account(account_id=30), **_registration_arguments())
  assert db.events[-2][0] == "commit"
  assert db.events[-1][0] == "rollback"
  assert len(uploaded) == 1 and deleted == uploaded
  assert db.persisted == []


def test_vehicle_routes_use_approved_driver_gate_for_owner_operations():
  routes = {
    (method, route.path): route
    for route in vehicle_router.routes
    for method in route.methods
  }
  expected = {
    ("POST", "/mine"),
    ("GET", "/mine/registration"),
    ("POST", "/mine/resubmit"),
  }
  assert expected <= routes.keys()
  for key in expected:
    route = routes[key]
    assert any(
      dependency.call is require_approved_driver
      for dependency in route.dependant.dependencies
    )
  document_route = routes[("GET", "/{vehicle_id}/registration-document")]
  assert any(
    dependency.call is require_admin_or_approved_driver
    for dependency in document_route.dependant.dependencies
  )

  account = Account(account_id=30, role=AccountRole.DRIVER)
  db = _FakeSession()
  db.driver.application_status = "pending"
  with pytest.raises(DriverApplicationGateError) as raised:
    require_approved_driver(account, db)
  assert raised.value.application_code == "application_pending"


def test_get_registration_status_never_returns_object_path():
  vehicle = SimpleNamespace(
    vehicle_id=88,
    plate_number="ABC123",
    body_number="BODY7",
    body_color="#1D9E75",
    vehicle_type="Minibus",
    registry_expiration=datetime(2030, 1, 29, tzinfo=timezone.utc),
    verification_status="verified",
    rejection_reason="must not show",
    reviewed_at=None,
    registration_doc_path="private/secret/path.jpg",
  )
  db = _FakeSession(vehicle=vehicle)
  result = get_my_vehicle_registration(db, Account(account_id=30))
  assert isinstance(result, VehicleRegistrationStatusResponse)
  assert result.rejection_reason is None
  assert result.has_document is True
  assert "registration_doc_path" not in result.model_dump()
  assert "private/secret/path.jpg" not in str(result.model_dump())


def test_resubmit_requires_rejected_status_and_compiled_update_is_guarded():
  vehicle = SimpleNamespace(vehicle_id=88, owner_id=7, verification_status="pending")
  with pytest.raises(HTTPException) as raised:
    resubmit_vehicle_registration(
      _FakeSession(vehicle=vehicle),
      Account(account_id=30),
      plate_number=None,
      body_number=None,
      body_color=None,
      vehicle_type=None,
      registry_expiration=None,
      document=None,
    )
  assert raised.value.status_code == 409
  assert raised.value.detail == "Only rejected vehicle registrations can be resubmitted."

  statement = _build_resubmit_statement(88, {"plate_number": "ABC123"}, None)
  sql = str(statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
  assert "vehicles.verification_status = 'rejected'" in sql
  assert "UPDATE vehicles SET plate_number" in sql
  assert "reviewed_by=NULL" in sql
  assert "rejection_reason=NULL" in sql


def _rejected_vehicle():
  return SimpleNamespace(
    vehicle_id=88,
    owner_id=7,
    plate_number="OLD123",
    body_number="OLD7",
    body_color="#1D9E75",
    vehicle_type="Minibus",
    registry_expiration=datetime(2030, 1, 29, tzinfo=timezone.utc),
    verification_status="rejected",
    reviewed_by=99,
    reviewed_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
    rejection_reason="Fix the document",
    registration_doc_path="vehicles/88/old.jpg",
  )


def test_resubmit_accepts_rejected_only_and_deletes_old_document_after_commit(monkeypatch):
  vehicle = _rejected_vehicle()
  db = _FakeSession(vehicle=vehicle)
  events = []
  monkeypatch.setattr(vehicle_document_storage, "upload_object", lambda *args: events.append("upload"))
  def delete_old(path):
    assert db.events[-1] == ("commit",)
    events.append(("delete", path))

  monkeypatch.setattr(vehicle_document_storage, "delete_object", delete_old)
  response = resubmit_vehicle_registration(
    db,
    Account(account_id=30),
    plate_number=" NEW123 ",
    body_number=" body-9 ",
    body_color=None,
    vehicle_type=None,
    registry_expiration=None,
    document=_upload(PNG),
  )
  assert response.model_dump() == {"vehicle_id": 88, "verification_status": "pending"}
  assert events[0] == "upload"
  assert db.events[-1] == ("commit",)
  assert events[-1] == ("delete", "vehicles/88/old.jpg")
  statement = next(item[1] for item in db.events if item[0] == "execute")
  compiled = str(statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
  assert "plate_number='NEW123'" in compiled
  assert "body_number='BODY-9'" in compiled
  audit = next(item for item in db.added if isinstance(item, AuditLog))
  assert audit.action == AuditAction.UPDATE
  assert audit.details == "Vehicle registration resubmitted"
  assert audit.context == {"account_id": 30, "vehicle_id": 88}


def test_resubmit_lost_conditional_update_cleans_new_object_and_returns_conflict(monkeypatch):
  db = _FakeSession(vehicle=_rejected_vehicle())
  db.claim_result = None
  deleted = []
  monkeypatch.setattr(vehicle_document_storage, "upload_object", lambda *args: None)
  monkeypatch.setattr(vehicle_document_storage, "delete_object", lambda path: deleted.append(path))
  with pytest.raises(HTTPException) as raised:
    resubmit_vehicle_registration(
      db,
      Account(account_id=30),
      plate_number=None,
      body_number=None,
      body_color=None,
      vehicle_type=None,
      registry_expiration=None,
      document=_upload(JPEG),
    )
  assert raised.value.status_code == 409
  assert raised.value.detail == "This vehicle registration is no longer available for resubmission."
  assert len(deleted) == 1 and deleted[0].startswith("vehicles/88/")
  assert not any(isinstance(item, AuditLog) for item in db.added)
  assert any(event[0] == "rollback" for event in db.events)


def test_document_route_owner_admin_and_other_driver_access(monkeypatch):
  db = _FakeSession()
  db.vehicle = SimpleNamespace(registration_doc_path="private/path.jpg")
  db.owner_matches = True
  monkeypatch.setattr(vehicle_document_storage, "create_signed_url", lambda path, expires_in: "https://signed.invalid/x")

  owner = Account(account_id=30, role=AccountRole.DRIVER)
  response = __import__("starlette.responses", fromlist=["Response"]).Response()
  result = get_vehicle_registration_document(88, response, db=db, account=owner)
  assert isinstance(result, VehicleRegistrationDocumentResponse)
  assert result.expires_in == 300
  assert response.headers["Cache-Control"] == "no-store"

  admin = Account(account_id=1, role=AccountRole.ADMIN)
  response = __import__("starlette.responses", fromlist=["Response"]).Response()
  assert get_vehicle_registration_document(88, response, db=db, account=admin).url.startswith("https://signed.invalid/")

  db.owner_matches = False
  with pytest.raises(HTTPException) as raised:
    get_vehicle_registration_document(88, __import__("starlette.responses", fromlist=["Response"]).Response(), db=db, account=owner)
  assert raised.value.status_code == 404
  assert raised.value.detail == "Vehicle registration document not found."


def test_document_route_maps_storage_failure_to_sanitized_503(monkeypatch):
  db = _FakeSession()
  db.vehicle = SimpleNamespace(registration_doc_path="private/secret.jpg")
  db.owner_matches = True
  monkeypatch.setattr(
    vehicle_document_storage,
    "create_signed_url",
    lambda *args, **kwargs: (_ for _ in ()).throw(vehicle_document_storage.StorageError()),
  )
  with pytest.raises(HTTPException) as raised:
    get_vehicle_registration_document(
      88,
      __import__("starlette.responses", fromlist=["Response"]).Response(),
      db=db,
      account=Account(account_id=30, role=AccountRole.DRIVER),
    )
  assert raised.value.status_code == 503
  assert raised.value.detail == "Document storage is unavailable."
  assert "private/secret.jpg" not in str(raised.value.detail)


def test_document_route_returns_same_not_found_for_vehicle_without_document():
  db = _FakeSession()
  db.vehicle = SimpleNamespace(vehicle_id=88, registration_doc_path=None)
  db.owner_matches = True
  with pytest.raises(HTTPException) as raised:
    get_vehicle_registration_document(
      88,
      __import__("starlette.responses", fromlist=["Response"]).Response(),
      db=db,
      account=Account(account_id=30, role=AccountRole.DRIVER),
    )
  assert raised.value.status_code == 404
  assert raised.value.detail == "Vehicle registration document not found."
