from datetime import date, datetime, time
from io import BufferedIOBase
import re
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException, UploadFile, status
from fastapi.exceptions import RequestValidationError
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import get_driver_profile
from app.enums import AuditAction
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.schemas.validators import normalize_philippine_datetime
from app.schemas.vehicle import VehicleBase
from app.schemas.vehicle_registration import (
  VehicleRegistrationResponse,
  VehicleRegistrationStatusResponse,
)
from app.services import vehicle_document_storage


PH_TIMEZONE = ZoneInfo("Asia/Manila")
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024
DOCUMENT_READ_CHUNK_BYTES = 64 * 1024
SIGNED_DOCUMENT_EXPIRES_SECONDS = 300
OWNED_VEHICLE_MESSAGE = "You already have a registered vehicle."
BORROWED_VEHICLE_MESSAGE = "Return your borrowed vehicle before registering your own."
NOT_REJECTED_MESSAGE = "Only rejected vehicle registrations can be resubmitted."
RESUBMIT_RACE_MESSAGE = "This vehicle registration is no longer available for resubmission."
STORAGE_UNAVAILABLE_MESSAGE = "Document storage is unavailable."
VEHICLE_REGISTRATION_CONFLICT_MESSAGE = (
  "Vehicle registration could not be completed because of a conflicting record."
)


def _field_error(field: str, message: str) -> None:
  raise RequestValidationError(
    [{"loc": ("body", field), "msg": message, "type": "value_error"}]
  )


def read_and_validate_document(document: UploadFile) -> tuple[bytes, str, str]:
  content = bytearray()
  stream: BufferedIOBase = document.file
  while len(content) <= MAX_DOCUMENT_BYTES:
    remaining_with_probe = MAX_DOCUMENT_BYTES + 1 - len(content)
    chunk = stream.read(min(DOCUMENT_READ_CHUNK_BYTES, remaining_with_probe))
    if not chunk:
      break
    content.extend(chunk)
    if len(content) > MAX_DOCUMENT_BYTES:
      raise HTTPException(
        status_code=413,
        detail="File is too large. Maximum size is 5 MB.",
      )

  data = bytes(content)
  if not data:
    _field_error("document", "Document file must not be empty.")
  if data.startswith(b"\xff\xd8\xff"):
    return data, "image/jpeg", "jpg"
  if data.startswith(b"\x89PNG\r\n\x1a\n"):
    return data, "image/png", "png"
  _field_error("document", "Document must be a JPEG or PNG file.")


def _registry_expiration(value: str) -> datetime:
  text = value.strip()
  try:
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
      parsed_date = date.fromisoformat(text)
      parsed = datetime.combine(parsed_date, time.min, tzinfo=PH_TIMEZONE)
    else:
      parsed = normalize_philippine_datetime(
        datetime.fromisoformat(text.replace("Z", "+00:00"))
      )
  except (TypeError, ValueError):
    _field_error("registry_expiration", "Enter a valid date or datetime.")

  local_expiration = parsed.astimezone(PH_TIMEZONE).date()
  if local_expiration < datetime.now(PH_TIMEZONE).date():
    _field_error(
      "registry_expiration",
      "Registration expiry cannot be before today in the Philippines.",
    )
  return parsed


def validate_vehicle_fields(
  *,
  plate_number: str,
  body_number: str,
  body_color: str,
  vehicle_type: str,
  registry_expiration: str,
) -> dict[str, object]:
  normalized_plate = plate_number.strip().upper()
  if not 1 <= len(normalized_plate) <= 8:
    _field_error("plate_number", "Plate number must be 1 to 8 characters.")

  normalized_body_number = body_number.strip().upper()
  if not 1 <= len(normalized_body_number) <= 10:
    _field_error("body_number", "Body number must be 1 to 10 characters.")

  normalized_vehicle_type = vehicle_type.strip()
  if not 1 <= len(normalized_vehicle_type) <= 50:
    _field_error("vehicle_type", "Vehicle type must be 1 to 50 characters.")

  try:
    normalized_color = VehicleBase.validate_hex_color(body_color)
  except ValueError as exc:
    _field_error("body_color", str(exc))

  return {
    "plate_number": normalized_plate,
    "body_number": normalized_body_number,
    "body_color": normalized_color,
    "vehicle_type": normalized_vehicle_type,
    "registry_expiration": _registry_expiration(registry_expiration),
  }


def _duplicate_field(
  db: Session,
  *,
  plate_number: str,
  body_number: str,
  exclude_vehicle_id: int | None = None,
) -> str | None:
  plate_query = db.query(Vehicle).filter(
    func.upper(Vehicle.plate_number) == plate_number.upper()
  )
  body_query = db.query(Vehicle).filter(
    func.upper(Vehicle.body_number) == body_number.upper()
  )
  if exclude_vehicle_id is not None:
    plate_query = plate_query.filter(Vehicle.vehicle_id != exclude_vehicle_id)
    body_query = body_query.filter(Vehicle.vehicle_id != exclude_vehicle_id)
  if plate_query.first() is not None:
    return "plate_number"
  if body_query.first() is not None:
    return "body_number"
  return None


def _raise_duplicate(field: str) -> None:
  raise HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail=f"{field} is already registered.",
  )


def _require_storage_available(callable_, *args, **kwargs):
  try:
    return callable_(*args, **kwargs)
  except vehicle_document_storage.StorageError:
    raise HTTPException(
      status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
      detail=STORAGE_UNAVAILABLE_MESSAGE,
    ) from None


def _delete_object_best_effort(path: str | None) -> None:
  if path is None:
    return
  try:
    vehicle_document_storage.delete_object(path)
  except vehicle_document_storage.StorageError:
    pass


def register_vehicle_for_driver(
  db: Session,
  driver_account: Account,
  *,
  plate_number: str,
  body_number: str,
  body_color: str,
  vehicle_type: str,
  registry_expiration: str,
  document: UploadFile,
) -> VehicleRegistrationResponse:
  fields = validate_vehicle_fields(
    plate_number=plate_number,
    body_number=body_number,
    body_color=body_color,
    vehicle_type=vehicle_type,
    registry_expiration=registry_expiration,
  )
  content, content_type, extension = read_and_validate_document(document)

  driver = get_driver_profile(db, driver_account)
  locked_driver = (
    db.query(User)
    .filter(User.user_id == driver.user_id)
    .with_for_update()
    .first()
  )
  if locked_driver is None:
    raise HTTPException(status_code=404, detail="Driver profile not found")

  if db.query(Vehicle.vehicle_id).filter(Vehicle.owner_id == locked_driver.user_id).count():
    raise HTTPException(status_code=409, detail=OWNED_VEHICLE_MESSAGE)
  if (
    db.query(VehicleBorrowerAssignment)
    .filter(VehicleBorrowerAssignment.borrower_id == locked_driver.user_id)
    .first()
    is not None
  ):
    raise HTTPException(status_code=409, detail=BORROWED_VEHICLE_MESSAGE)

  duplicate = _duplicate_field(
    db,
    plate_number=fields["plate_number"],
    body_number=fields["body_number"],
  )
  if duplicate:
    _raise_duplicate(duplicate)

  vehicle = Vehicle(
    owner_id=locked_driver.user_id,
    plate_number=fields["plate_number"],
    body_number=fields["body_number"],
    body_color=fields["body_color"],
    vehicle_type=fields["vehicle_type"],
    registry_expiration=fields["registry_expiration"],
    is_registered=False,
    verification_status="pending",
  )
  object_path: str | None = None
  try:
    db.add(vehicle)
    db.flush()
    vehicle_id = vehicle.vehicle_id
    object_path = f"vehicles/{vehicle_id}/{uuid4().hex}.{extension}"
    _require_storage_available(
      vehicle_document_storage.upload_object,
      object_path,
      content,
      content_type,
    )
    vehicle.registration_doc_path = object_path
    db.add(
      AuditLog(
        actor_id=driver_account.account_id,
        actor_type="account",
        action=AuditAction.CREATE,
        target_table="vehicles",
        target_id=vehicle_id,
        details="Vehicle registration submitted",
        context={"account_id": driver_account.account_id, "vehicle_id": vehicle_id},
      )
    )
    db.commit()
  except IntegrityError as exc:
    db.rollback()
    _delete_object_best_effort(object_path)
    duplicate = _duplicate_field(
      db,
      plate_number=fields["plate_number"],
      body_number=fields["body_number"],
    )
    if duplicate:
      _raise_duplicate(duplicate)
    raise HTTPException(
      status_code=409,
      detail=VEHICLE_REGISTRATION_CONFLICT_MESSAGE,
    ) from exc
  except HTTPException:
    db.rollback()
    _delete_object_best_effort(object_path)
    raise
  except Exception:
    db.rollback()
    _delete_object_best_effort(object_path)
    raise

  return VehicleRegistrationResponse(
    vehicle_id=vehicle_id,
    verification_status="pending",
  )


def get_my_vehicle_registration(
  db: Session, driver_account: Account
) -> VehicleRegistrationStatusResponse:
  driver = get_driver_profile(db, driver_account)
  vehicle = db.query(Vehicle).filter(Vehicle.owner_id == driver.user_id).first()
  if vehicle is None:
    raise HTTPException(status_code=404, detail="Vehicle registration not found.")
  return VehicleRegistrationStatusResponse(
    vehicle_id=vehicle.vehicle_id,
    plate_number=vehicle.plate_number,
    body_number=vehicle.body_number,
    body_color=vehicle.body_color,
    vehicle_type=vehicle.vehicle_type,
    registry_expiration=vehicle.registry_expiration,
    verification_status=vehicle.verification_status,
    rejection_reason=(
      vehicle.rejection_reason if vehicle.verification_status == "rejected" else None
    ),
    reviewed_at=vehicle.reviewed_at,
    has_document=bool(vehicle.registration_doc_path),
  )


def _build_resubmit_statement(vehicle_id: int, fields: dict[str, object], path: str | None):
  values = {
    **fields,
    "verification_status": "pending",
    "reviewed_by": None,
    "reviewed_at": None,
    "rejection_reason": None,
  }
  if path is not None:
    values["registration_doc_path"] = path
  return (
    update(Vehicle)
    .where(Vehicle.vehicle_id == vehicle_id, Vehicle.verification_status == "rejected")
    .values(**values)
    .returning(Vehicle.vehicle_id)
  )


def resubmit_vehicle_registration(
  db: Session,
  driver_account: Account,
  *,
  plate_number: str | None,
  body_number: str | None,
  body_color: str | None,
  vehicle_type: str | None,
  registry_expiration: str | None,
  document: UploadFile | None,
) -> VehicleRegistrationResponse:
  driver = get_driver_profile(db, driver_account)
  vehicle = db.query(Vehicle).filter(Vehicle.owner_id == driver.user_id).first()
  if vehicle is None:
    raise HTTPException(status_code=404, detail="Vehicle registration not found.")
  if vehicle.verification_status != "rejected":
    raise HTTPException(status_code=409, detail=NOT_REJECTED_MESSAGE)

  submitted = {
    "plate_number": plate_number,
    "body_number": body_number,
    "body_color": body_color,
    "vehicle_type": vehicle_type,
    "registry_expiration": registry_expiration,
  }
  effective = {
    key: value if value is not None else getattr(vehicle, key)
    for key, value in submitted.items()
  }
  validated = validate_vehicle_fields(
    plate_number=str(effective["plate_number"]),
    body_number=str(effective["body_number"]),
    body_color=str(effective["body_color"]),
    vehicle_type=str(effective["vehicle_type"]),
    registry_expiration=(
      registry_expiration
      if registry_expiration is not None
      else effective["registry_expiration"].isoformat()
    ),
  )
  changed_fields = {
    key: validated[key]
    for key, requested in submitted.items()
    if requested is not None and validated[key] != getattr(vehicle, key)
  }
  duplicate = _duplicate_field(
    db,
    plate_number=validated["plate_number"],
    body_number=validated["body_number"],
    exclude_vehicle_id=vehicle.vehicle_id,
  )
  if duplicate:
    _raise_duplicate(duplicate)

  content = None
  content_type = None
  extension = None
  if document is not None:
    content, content_type, extension = read_and_validate_document(document)

  new_path = None
  vehicle_id = vehicle.vehicle_id
  old_path = vehicle.registration_doc_path
  if document is not None:
    new_path = f"vehicles/{vehicle_id}/{uuid4().hex}.{extension}"
    _require_storage_available(
      vehicle_document_storage.upload_object,
      new_path,
      content,
      content_type,
    )

  try:
    claimed_vehicle_id = db.execute(
      _build_resubmit_statement(vehicle_id, changed_fields, new_path)
    ).scalar_one_or_none()
    if claimed_vehicle_id is None:
      db.rollback()
      _delete_object_best_effort(new_path)
      raise HTTPException(status_code=409, detail=RESUBMIT_RACE_MESSAGE)
    db.add(
      AuditLog(
        actor_id=driver_account.account_id,
        actor_type="account",
        action=AuditAction.UPDATE,
        target_table="vehicles",
        target_id=vehicle_id,
        details="Vehicle registration resubmitted",
        context={"account_id": driver_account.account_id, "vehicle_id": vehicle_id},
      )
    )
    db.commit()
  except IntegrityError as exc:
    db.rollback()
    _delete_object_best_effort(new_path)
    duplicate = _duplicate_field(
      db,
      plate_number=validated["plate_number"],
      body_number=validated["body_number"],
      exclude_vehicle_id=vehicle.vehicle_id,
    )
    if duplicate:
      _raise_duplicate(duplicate)
    raise HTTPException(
      status_code=409,
      detail=VEHICLE_REGISTRATION_CONFLICT_MESSAGE,
    ) from exc
  except HTTPException:
    raise
  except Exception:
    db.rollback()
    _delete_object_best_effort(new_path)
    raise

  if new_path is not None and old_path is not None:
    _delete_object_best_effort(old_path)
  return VehicleRegistrationResponse(
    vehicle_id=vehicle_id,
    verification_status="pending",
  )


def get_registration_document_path(db: Session, vehicle_id: int) -> str:
  vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == vehicle_id).first()
  if vehicle is None or not vehicle.registration_doc_path:
    raise HTTPException(status_code=404, detail="Vehicle registration document not found.")
  return vehicle.registration_doc_path


def is_vehicle_owner(db: Session, vehicle_id: int, account_id: int) -> bool:
  return (
    db.query(Vehicle.vehicle_id)
    .join(User, Vehicle.owner_id == User.user_id)
    .filter(Vehicle.vehicle_id == vehicle_id, User.account_id == account_id)
    .first()
    is not None
  )
