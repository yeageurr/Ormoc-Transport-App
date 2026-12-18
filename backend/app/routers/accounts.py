from zoneinfo import ZoneInfo
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.account import Account
from app.models.user import User
from app.models.trip import Trip
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.schemas.user import DriverAdminResponse, UserResponse
from app.schemas.vehicle import VehicleResponse
from app.core.permissions import require_role
from app.enums import AccountRole, AccountStatus

router = APIRouter()
PH_TIMEZONE = ZoneInfo("Asia/Manila")


def generate_temp_password(num: str) -> str:
  return num


def _build_portal_users_query(db: Session):
  return (
    db.query(User)
    .join(Account, User.account_id == Account.account_id)
    .filter(Account.role == AccountRole.DRIVER)
    .options(
      joinedload(User.account),
      joinedload(User.vehicle).joinedload(Vehicle.borrower_assignments),
      joinedload(User.borrower_assignments).joinedload(VehicleBorrowerAssignment.vehicle),
    )
    .order_by(Account.created_on.desc())
  )


@router.get("/portal-users")
def list_portal_users(
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  """Return driver account and current route-trip details for the admin portal."""
  users = _build_portal_users_query(db).all()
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
  response["application_status"] = driver.application_status
  response["vehicle_details"] = (
    VehicleResponse.model_validate(driver.active_vehicle).model_dump()
    if driver.active_vehicle else None
  )
  return response


def _build_admin_drivers_query(db: Session, application_status: str | None):
  query = (
    db.query(User)
    .join(Account, User.account_id == Account.account_id)
    .filter(Account.role == AccountRole.DRIVER)
    .options(
      joinedload(User.account),
      joinedload(User.vehicle).joinedload(Vehicle.borrower_assignments),
      joinedload(User.borrower_assignments).joinedload(VehicleBorrowerAssignment.vehicle),
    )
  )
  if application_status is not None:
    query = query.filter(User.application_status == application_status)
  return query


@router.get("/drivers", response_model=list[DriverAdminResponse])
def list_drivers(
  application_status: Literal["pending", "approved", "rejected"] | None = None,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  drivers = _build_admin_drivers_query(db, application_status).all()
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
