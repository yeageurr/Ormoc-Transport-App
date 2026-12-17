from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_

from app.database import get_db
from app.models.account import Account
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.schemas.vehicle import VehicleResponse, VehicleAdminResponse
from app.schemas.user import UserResponse
from app.core.permissions import require_role, require_approved_driver
from app.enums import AccountRole, AccountStatus, VehicleActivityStatus

router = APIRouter()


def _driver_assignment_summary(driver: User | None):
  if driver is None:
    return None
  return {
    "user_id": driver.user_id,
    "driver_id": driver.driver_id,
    "first_name": driver.first_name,
    "last_name": driver.last_name,
    "contact_number": driver.contact_number,
    "role": driver.account.role,
    "account_status": driver.account.status,
  }


def _admin_vehicle_response(vehicle: Vehicle) -> dict:
  response = VehicleResponse.model_validate(vehicle).model_dump()
  response["owner"] = _driver_assignment_summary(vehicle.owner)
  borrowers = [_driver_assignment_summary(assignment.borrower) for assignment in vehicle.borrower_assignments]
  response["borrowers"] = borrowers
  response["borrower_ids"] = [borrower["user_id"] for borrower in borrowers]
  response["borrower_id"] = response["borrower_ids"][0] if response["borrower_ids"] else None
  return response


def _load_vehicle_assignments(query):
  return query.options(
    joinedload(Vehicle.owner).joinedload(User.account),
    joinedload(Vehicle.borrower_assignments).joinedload(VehicleBorrowerAssignment.borrower).joinedload(User.account),
  )


@router.get("/eligible-owners", response_model=list[UserResponse])
def list_eligible_owners(
  vehicle_id: int | None = None,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  """Active, unassigned drivers, plus the current owner while editing."""
  return (
    db.query(User)
    .outerjoin(Vehicle, Vehicle.owner_id == User.user_id)
    .join(Account, User.account_id == Account.account_id)
    .filter(
      and_(
        or_(
          Vehicle.vehicle_id == vehicle_id,
          and_(Vehicle.vehicle_id.is_(None), Account.status == AccountStatus.ACTIVE),
        ),
        Account.role == AccountRole.DRIVER,
      )
    )
    .all()
  )


@router.get("/eligible-borrowers", response_model=list[UserResponse])
def list_eligible_borrowers(
  vehicle_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == vehicle_id).first()
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
  return (
    db.query(User)
    .join(Account, User.account_id == Account.account_id)
    .outerjoin(VehicleBorrowerAssignment, VehicleBorrowerAssignment.borrower_id == User.user_id)
    .filter(
      Account.role == AccountRole.DRIVER,
      Account.status == AccountStatus.ACTIVE,
      User.user_id != vehicle.owner_id,
      or_(VehicleBorrowerAssignment.borrower_id.is_(None), VehicleBorrowerAssignment.vehicle_id == vehicle_id),
    )
    .order_by(User.first_name.asc(), User.last_name.asc())
    .all()
  )


@router.get("", response_model=list[VehicleAdminResponse])
def list_vehicles(
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  vehicles = _load_vehicle_assignments(db.query(Vehicle)).order_by(Vehicle.plate_number.asc()).all()
  return [_admin_vehicle_response(vehicle) for vehicle in vehicles]


@router.get("/borrowable", response_model=list[VehicleResponse])
def list_borrowable_vehicles(
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  """Vehicles with an active owner that can accept additional driver assignments."""
  return (
    db.query(Vehicle)
    .join(User, Vehicle.owner_id == User.user_id)
    .join(Account, User.account_id == Account.account_id)
    .filter(
      Vehicle.activity_status == VehicleActivityStatus.ACTIVE,
      Account.status == AccountStatus.ACTIVE,
    )
    .order_by(Vehicle.plate_number.asc())
    .all()
  )


@router.get("/driver/mine", response_model=VehicleResponse)
def get_my_vehicle(
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  """Return the vehicle assigned to the authenticated driver for reservation forms."""
  user = (
    db.query(User)
    .options(
      joinedload(User.vehicle).joinedload(Vehicle.borrower_assignments),
      joinedload(User.borrower_assignments).joinedload(VehicleBorrowerAssignment.vehicle),
    )
    .filter(User.account_id == driver_account.account_id)
    .first()
  )
  if user is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver profile not found")
  vehicle = user.active_vehicle
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No vehicle is assigned to your account")
  return vehicle


@router.get("/{vehicle_id}", response_model=VehicleAdminResponse)
def get_vehicle(
  vehicle_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  vehicle = _load_vehicle_assignments(db.query(Vehicle)).filter(Vehicle.vehicle_id == vehicle_id).first()
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
  return _admin_vehicle_response(vehicle)
