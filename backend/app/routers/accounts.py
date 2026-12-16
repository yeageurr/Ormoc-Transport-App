from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.account import Account
from app.models.user import User
from app.models.trip import Trip
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.schemas.user import DriverAdminResponse, DriverAdminUpdate, UserResponse
from app.schemas.vehicle import VehicleResponse
from app.core.permissions import require_role
from app.enums import AccountRole, AccountStatus
from app.services.account_activity_email import notify_driver_profile_updated

router = APIRouter()
PH_TIMEZONE = ZoneInfo("Asia/Manila")


def generate_temp_password(num: str) -> str:
  return num


@router.get("/portal-users")
def list_portal_users(
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  """Return driver account and current route-trip details for the admin portal."""
  users = (
    db.query(User)
    .join(Account)
    .filter(Account.role == AccountRole.DRIVER)
    .options(
      joinedload(User.account),
      joinedload(User.vehicle).joinedload(Vehicle.borrower_assignments),
      joinedload(User.borrower_assignments).joinedload(VehicleBorrowerAssignment.vehicle),
    )
    .order_by(Account.created_on.desc())
    .all()
  )
  rows = []
  for user in users:
    trip = (
      db.query(Trip)
      .filter(Trip.driver_id == user.user_id, Trip.is_complete.is_(False))
      .order_by(Trip.time_departed.desc())
      .first()
    )
    route = trip.route if trip else None
    vehicle = trip.vehicle if trip else user.active_vehicle
    origin = route.origin.terminal_name if route and route.origin else "Terminal"
    destination = route.destination.name if route and route.destination else "Destination"
    rows.append({
      "account_id": user.account.account_id,
      "account_code": user.account.account_code,
      "username": user.account.username,
      "email": user.account.email,
      "role": user.account.role.value,
      "status": user.account.status.value,
      "created_on": user.account.created_on,
      "last_login": user.account.last_login,
      "personal": {
        "driver_id": user.driver_id,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "contact_number": user.contact_number,
        "email": user.email,
        "license_num": user.license_num,
        "license_expiry": user.license_expiry,
      },
      "vehicle": _vehicle_summary(user.active_vehicle),
      "current_assignment": None,
      "current_trip": {
        "trip_id": trip.trip_id,
        "direction": trip.status.value,
        "started_at": trip.time_departed,
        "route": {
          "route_id": route.route_id,
          "name": f"{origin} ↔ {destination}",
          "origin": origin,
          "destination": destination,
          "distance_km": float(route.distance) if route.distance is not None else None,
        } if route else None,
        "vehicle": _vehicle_summary(vehicle),
        "ticket": None,
      } if trip else None,
    })
  return rows


def _vehicle_summary(vehicle: Vehicle | None):
  if vehicle is None:
    return None
  return {
    "vehicle_id": vehicle.vehicle_id,
    "plate_number": vehicle.plate_number.upper(),
    "body_number": vehicle.body_number,
    "body_color": vehicle.body_color,
    "vehicle_type": vehicle.vehicle_type,
    "condition": vehicle.condition.value,
    "activity_status": vehicle.activity_status.value if vehicle.activity_status else None,
    "is_registered": vehicle.is_registered,
    "registry_expiration": vehicle.registry_expiration,
  }


def _admin_driver_response(driver: User) -> dict:
  response = UserResponse.model_validate(driver).model_dump()
  response["vehicle_details"] = (
    VehicleResponse.model_validate(driver.active_vehicle).model_dump()
    if driver.active_vehicle else None
  )
  return response


@router.get("/drivers", response_model=list[DriverAdminResponse])
def list_drivers(
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  drivers = (
    db.query(User)
    .join(Account)
    .filter(Account.role == AccountRole.DRIVER)
    .options(
      joinedload(User.account),
      joinedload(User.vehicle).joinedload(Vehicle.borrower_assignments),
      joinedload(User.borrower_assignments).joinedload(VehicleBorrowerAssignment.vehicle),
    )
    .all()
  )
  return [
    {
      **_admin_driver_response(driver),
      "vehicle_plate_number": driver.active_vehicle.plate_number.upper() if driver.active_vehicle else None,
    }
    for driver in drivers
  ]


@router.patch("/drivers/{user_id}/suspend")
async def suspend_driver(
  user_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  driver = db.query(User).filter(User.user_id == user_id).first()
  if driver is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")

  driver.account.status = AccountStatus.SUSPENDED
  db.commit()

  from app.services.audit_service import log_action
  from app.enums import AuditAction
  log_action(
    db, admin.account_id, AuditAction.SUSPEND, "accounts", driver.account_id,
    f"Suspended driver account for {driver.first_name} {driver.last_name}",
  )

  from app.routers.notifications import send_targeted_notification
  from app.enums import NotificationType
  await send_targeted_notification(
    db, driver.account_id, NotificationType.SUSPENSION,
    "Your account has been suspended, please try contacting your system administrator for further assistance",
  )

  return {"detail": f"Driver {driver.first_name} {driver.last_name} has been suspended"}


@router.patch("/drivers/{user_id}/reactivate")
async def reactivate_driver(
  user_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  """Reactivate a suspended or disabled driver account."""
  driver = db.query(User).filter(User.user_id == user_id).first()
  if driver is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")

  if driver.account.status not in (AccountStatus.SUSPENDED, AccountStatus.DISABLED):
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail=f"Driver is currently '{driver.account.status.value}', not suspended or disabled — nothing to reactivate",
    )

  previous_status = driver.account.status.value
  driver.account.status = AccountStatus.ACTIVE
  db.commit()

  from app.services.audit_service import log_action
  from app.enums import AuditAction
  log_action(
    db, admin.account_id, AuditAction.UPDATE, "accounts", driver.account_id,
    f"Reactivated driver account for {driver.first_name} {driver.last_name} (was {previous_status})",
  )

  from app.routers.notifications import send_targeted_notification
  from app.enums import NotificationType
  await send_targeted_notification(
    db, driver.account_id, NotificationType.SUSPENSION,
    "Your account has been reactivated. You may now log in normally.",
  )

  return {"detail": f"Driver {driver.first_name} {driver.last_name} has been reactivated"}


@router.patch("/drivers/{user_id}", response_model=DriverAdminResponse)
def admin_update_driver(
  user_id: int,
  payload: DriverAdminUpdate,
  request: Request,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  """Update driver account/profile details without changing any vehicle record."""
  driver = (
    db.query(User)
    .options(
      joinedload(User.account),
      joinedload(User.vehicle).joinedload(Vehicle.borrower_assignments),
      joinedload(User.borrower_assignments).joinedload(VehicleBorrowerAssignment.vehicle),
    )
    .filter(User.user_id == user_id)
    .first()
  )
  if driver is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")

  previous_emails = (driver.email, driver.account.email)
  update_data = payload.model_dump(exclude_unset=True)
  if not update_data:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide at least one field to update")

  changed_fields = []

  if "contact_number" in update_data and update_data["contact_number"] != driver.contact_number:
    phone = update_data["contact_number"]
    duplicate_account = db.query(Account).filter(
      Account.username == phone,
      Account.account_id != driver.account_id,
    ).first()
    duplicate_user = db.query(User).filter(
      User.contact_number == phone,
      User.user_id != driver.user_id,
    ).first()
    if duplicate_account or duplicate_user:
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That phone number is already in use")
    driver.contact_number = phone
    driver.account.username = phone
    changed_fields.append("login phone number")

  if "email" in update_data:
    email = str(update_data["email"]).strip().lower() if update_data["email"] is not None else None
    if email != driver.email or email != driver.account.email:
      if email:
        duplicate_account = db.query(Account).filter(
          func.lower(Account.email) == email.lower(),
          Account.account_id != driver.account_id,
        ).first()
        duplicate_user = db.query(User).filter(
          func.lower(User.email) == email.lower(),
          User.user_id != driver.user_id,
        ).first()
        if duplicate_account or duplicate_user:
          raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That email address is already in use")
      driver.email = email
      driver.account.email = email
      changed_fields.append("email")

  for field in ("first_name", "last_name"):
    if field in update_data and update_data[field] != getattr(driver, field):
      setattr(driver, field, update_data[field])
      changed_fields.append(field.replace("_", " "))

  if "license_num" in update_data and update_data["license_num"] != driver.license_num:
    existing = db.query(User).filter(User.license_num == update_data["license_num"]).first()
    if existing:
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="License number already in use")
    driver.license_num = update_data["license_num"]
    changed_fields.append("driver license number")

  if "license_expiry" in update_data and update_data["license_expiry"] != driver.license_expiry:
    driver.license_expiry = update_data["license_expiry"]
    changed_fields.append("driver license expiry")

  if changed_fields:
    db.commit()
    db.refresh(driver)

  if changed_fields:
    from app.services.audit_service import log_action
    from app.enums import AuditAction
    log_action(
      db, admin.account_id, AuditAction.UPDATE, "users", driver.user_id,
      f"Admin updated {', '.join(changed_fields)} for {driver.first_name} {driver.last_name}",
    )
    notify_driver_profile_updated((*previous_emails, driver.email, driver.account.email), request)

  response = _admin_driver_response(driver)
  response["vehicle_plate_number"] = driver.active_vehicle.plate_number.upper() if driver.active_vehicle else None
  return response


@router.delete("/drivers/{user_id}")
def delete_driver(
  user_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  """Soft-delete only — flips status to DISABLED rather than actually
  removing the row, preserving historical trip records
  tied to this driver via FK. Matches the disabled/suspended distinction
  established earlier: disabled = permanent, not expected to come back."""
  driver = db.query(User).filter(User.user_id == user_id).first()
  if driver is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver not found")

  driver.account.status = AccountStatus.DISABLED
  db.commit()

  from app.services.audit_service import log_action
  from app.enums import AuditAction
  log_action(
    db, admin.account_id, AuditAction.DELETE, "accounts", driver.account_id,
    f"Disabled (soft-deleted) driver account for {driver.first_name} {driver.last_name}",
  )

  return {"detail": f"Driver {driver.first_name} {driver.last_name} has been disabled"}
