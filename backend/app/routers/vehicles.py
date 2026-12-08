from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_

from app.database import get_db
from app.models.account import Account
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.models.trip import Trip
from app.schemas.vehicle import (
  VehicleCreate, VehicleUpdate, VehicleResponse, VehicleAdminResponse,
  VehicleOwnershipTransfer, VehicleBorrowerCreate,
)
from app.schemas.user import UserResponse
from app.core.permissions import require_role
from app.enums import AccountRole, AccountStatus, VehicleActivityStatus
from app.services.audit_service import log_action
from app.enums import AuditAction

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


@router.post("", response_model=VehicleResponse, status_code=status.HTTP_201_CREATED)
def create_vehicle(
  payload: VehicleCreate,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  owner = db.query(User).filter(User.user_id == payload.owner_id).with_for_update().first()
  if owner is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Owner (driver) not found")

  if owner.account.status != AccountStatus.ACTIVE:
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail="Only an active driver account can be assigned a vehicle",
    )

  existing_vehicle_for_owner = db.query(Vehicle).filter(Vehicle.owner_id == payload.owner_id).first()
  if existing_vehicle_for_owner:
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail="This driver already owns a vehicle — ownership is strictly one vehicle per driver",
    )

  existing_plate = db.query(Vehicle).filter(Vehicle.plate_number == payload.plate_number).first()
  if existing_plate:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Plate number already registered")

  existing_body_number = db.query(Vehicle).filter(Vehicle.body_number == payload.body_number).first()
  if existing_body_number:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Body number already registered")

  vehicle = Vehicle(
    owner_id=payload.owner_id,
    body_color=payload.body_color,
    body_number=payload.body_number,
    plate_number=payload.plate_number,
    vehicle_type=payload.vehicle_type,
    registry_expiration=payload.registry_expiration,
    is_registered=True,
  )
  db.add(vehicle)
  db.commit()
  db.refresh(vehicle)


  log_action(
    db, admin.account_id, AuditAction.CREATE, "vehicles", vehicle.vehicle_id,
    f"Created vehicle {vehicle.plate_number} for {owner.first_name} {owner.last_name}",
  )

  return vehicle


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
  driver_account: Account = Depends(require_role(AccountRole.DRIVER)),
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


@router.patch("/{vehicle_id}", response_model=VehicleAdminResponse)
def update_vehicle(
  vehicle_id: int,
  payload: VehicleUpdate,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  vehicle = _load_vehicle_assignments(db.query(Vehicle)).filter(Vehicle.vehicle_id == vehicle_id).first()
  if vehicle is None:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail="Vehicle not found"
    )

  if vehicle.owner is None or vehicle.owner.account is None or vehicle.owner.account.role != AccountRole.DRIVER:
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail="Vehicle has no valid primary driver owner",
    )
  update_data = payload.model_dump(exclude_unset=True)
  changes: list[str] = []

  if "plate_number" in update_data and update_data["plate_number"] != vehicle.plate_number:
    duplicate_plate = db.query(Vehicle).filter(
      Vehicle.plate_number == update_data["plate_number"],
      Vehicle.vehicle_id != vehicle_id,
    ).first()
    if duplicate_plate:
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Plate number already registered")
    changes.append(f"plate number {vehicle.plate_number} → {update_data['plate_number']}")

  if "body_number" in update_data and update_data["body_number"] != vehicle.body_number:
    duplicate_body_number = db.query(Vehicle).filter(
      Vehicle.body_number == update_data["body_number"],
      Vehicle.vehicle_id != vehicle_id,
    ).first()
    if duplicate_body_number:
      raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Body number already registered")
    changes.append(f"body number {vehicle.body_number} → {update_data['body_number']}")

  for field, value in update_data.items():
    if field == "plate_number" and value != vehicle.plate_number:
      continue
    if field == "body_number" and value != vehicle.body_number:
      continue
    if field == "body_color" and value != vehicle.body_color:
      changes.append(f"body color {vehicle.body_color} → {value}")
    elif field == "is_registered" and value != vehicle.is_registered:
      changes.append("registration status")
    elif field == "condition" and value != vehicle.condition:
      changes.append(f"condition {vehicle.condition.value} → {value.value}")
    elif field == "registry_expiration" and value != vehicle.registry_expiration:
      changes.append("registry expiration")

  for field, value in update_data.items():
    setattr(vehicle, field, value)

  db.commit()
  db.refresh(vehicle)

  log_action(
    db, admin.account_id, AuditAction.UPDATE, "vehicles", vehicle_id,
    f"Updated vehicle {vehicle.plate_number}: {', '.join(changes) or 'no field changes'}",
  )

  refreshed_vehicle = _load_vehicle_assignments(db.query(Vehicle)).filter(Vehicle.vehicle_id == vehicle_id).first()
  return _admin_vehicle_response(refreshed_vehicle)


@router.post("/{vehicle_id}/transfer-ownership", response_model=VehicleAdminResponse)
def transfer_vehicle_ownership(
  vehicle_id: int,
  payload: VehicleOwnershipTransfer,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == vehicle_id).with_for_update().first()
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")

  active_trip = db.query(Trip).filter(Trip.vehicle_id == vehicle_id, Trip.is_complete.is_(False)).first()
  if active_trip:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ownership cannot be transferred while this vehicle has an active trip")

  previous_owner = db.query(User).filter(User.user_id == vehicle.owner_id).with_for_update().first()
  new_owner = db.query(User).filter(User.user_id == payload.new_owner_id).with_for_update().first()
  if previous_owner is None or previous_owner.account is None or previous_owner.account.role != AccountRole.DRIVER:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Vehicle has no valid primary driver owner")
  if new_owner is None or new_owner.account is None or new_owner.account.role != AccountRole.DRIVER:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="New owner must be an existing driver")
  if new_owner.account.status != AccountStatus.ACTIVE:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="New owner must have an active account")
  if new_owner.user_id == previous_owner.user_id:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Select a different driver as the new owner")

  other_owned_vehicle = db.query(Vehicle.vehicle_id).filter(
    Vehicle.owner_id == new_owner.user_id,
    Vehicle.vehicle_id != vehicle_id,
  ).first()
  if other_owned_vehicle:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The selected driver already owns another vehicle")

  current_new_owner_assignment = db.query(VehicleBorrowerAssignment).filter(
    VehicleBorrowerAssignment.vehicle_id == vehicle_id,
    VehicleBorrowerAssignment.borrower_id == new_owner.user_id,
  ).with_for_update().first()
  if current_new_owner_assignment:
    db.delete(current_new_owner_assignment)

  previous_owner_assignment = db.query(VehicleBorrowerAssignment).filter(
    VehicleBorrowerAssignment.borrower_id == previous_owner.user_id,
  ).with_for_update().first()
  if payload.keep_previous_owner_as_borrower:
    if previous_owner_assignment and previous_owner_assignment.vehicle_id != vehicle_id:
      raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Previous owner is already assigned as a borrower to another vehicle; remove that assignment first",
      )
    if previous_owner_assignment is None:
      db.add(VehicleBorrowerAssignment(vehicle_id=vehicle_id, borrower_id=previous_owner.user_id))
  elif previous_owner_assignment and previous_owner_assignment.vehicle_id == vehicle_id:
    db.delete(previous_owner_assignment)

  vehicle.owner_id = new_owner.user_id
  db.flush()
  log_action(
    db, admin.account_id, AuditAction.UPDATE, "vehicles", vehicle_id,
    f"Transferred ownership of vehicle {vehicle.plate_number} from {previous_owner.first_name} {previous_owner.last_name} to {new_owner.first_name} {new_owner.last_name}; previous owner {'retained as borrower' if payload.keep_previous_owner_as_borrower else 'removed from vehicle'}",
    context={
      "event": "ownership_transfer",
      "previous_owner_id": previous_owner.user_id,
      "new_owner_id": new_owner.user_id,
      "keep_previous_owner_as_borrower": payload.keep_previous_owner_as_borrower,
    },
  )
  refreshed_vehicle = _load_vehicle_assignments(db.query(Vehicle)).filter(Vehicle.vehicle_id == vehicle_id).first()
  return _admin_vehicle_response(refreshed_vehicle)


@router.post("/{vehicle_id}/borrowers", response_model=VehicleAdminResponse)
def add_vehicle_borrower(
  vehicle_id: int,
  payload: VehicleBorrowerCreate,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == vehicle_id).with_for_update().first()
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
  if vehicle.activity_status != VehicleActivityStatus.ACTIVE:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Borrowers can only be added while the vehicle is available")
  if vehicle.owner is None or vehicle.owner.account is None or vehicle.owner.account.status != AccountStatus.ACTIVE:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The vehicle's primary owner account must be active")
  if db.query(Trip.trip_id).filter(Trip.vehicle_id == vehicle_id, Trip.is_complete.is_(False)).first():
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Borrower assignments cannot change during an active trip")

  borrower = db.query(User).join(Account).filter(User.user_id == payload.borrower_id).with_for_update().first()
  if borrower is None or borrower.account.role != AccountRole.DRIVER:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Borrower must be an existing driver")
  if borrower.account.status != AccountStatus.ACTIVE:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Borrower account must be active")
  if borrower.user_id == vehicle.owner_id:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The primary owner cannot also be a borrower")
  existing_assignment = db.query(VehicleBorrowerAssignment).filter(
    VehicleBorrowerAssignment.borrower_id == borrower.user_id,
  ).with_for_update().first()
  if existing_assignment:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This driver is already assigned as a borrower")

  db.add(VehicleBorrowerAssignment(vehicle_id=vehicle_id, borrower_id=borrower.user_id))
  db.flush()
  log_action(
    db, admin.account_id, AuditAction.UPDATE, "vehicles", vehicle_id,
    f"Assigned {borrower.first_name} {borrower.last_name} as a borrower of vehicle {vehicle.plate_number}",
    context={"event": "borrower_added", "borrower_id": borrower.user_id},
  )
  refreshed_vehicle = _load_vehicle_assignments(db.query(Vehicle)).filter(Vehicle.vehicle_id == vehicle_id).first()
  return _admin_vehicle_response(refreshed_vehicle)


@router.delete("/{vehicle_id}/borrowers/{borrower_id}", response_model=VehicleAdminResponse)
def remove_vehicle_borrower(
  vehicle_id: int,
  borrower_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == vehicle_id).with_for_update().first()
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")
  if db.query(Trip.trip_id).filter(Trip.vehicle_id == vehicle_id, Trip.is_complete.is_(False)).first():
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Borrower assignments cannot change during an active trip")
  assignment = db.query(VehicleBorrowerAssignment).filter(
    VehicleBorrowerAssignment.vehicle_id == vehicle_id,
    VehicleBorrowerAssignment.borrower_id == borrower_id,
  ).with_for_update().first()
  if assignment is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Borrower assignment not found")
  borrower = assignment.borrower
  db.delete(assignment)
  db.flush()
  log_action(
    db, admin.account_id, AuditAction.UPDATE, "vehicles", vehicle_id,
    f"Removed {borrower.first_name} {borrower.last_name} from vehicle {vehicle.plate_number} borrower assignments",
    context={"event": "borrower_removed", "borrower_id": borrower_id},
  )
  refreshed_vehicle = _load_vehicle_assignments(db.query(Vehicle)).filter(Vehicle.vehicle_id == vehicle_id).first()
  return _admin_vehicle_response(refreshed_vehicle)


@router.delete("/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vehicle(
  vehicle_id: int,
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  """Permanently remove a vehicle that has no trip history."""
  vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == vehicle_id).first()
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vehicle not found")

  has_trip_history = db.query(Trip.trip_id).filter(Trip.vehicle_id == vehicle_id).first()
  if has_trip_history:
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail="This vehicle has trip history and cannot be deleted",
    )

  plate_number = vehicle.plate_number
  db.delete(vehicle)
  db.commit()

  log_action(
    db, admin.account_id, AuditAction.DELETE, "vehicles", vehicle_id,
    f"Deleted unused vehicle {plate_number}",
  )
