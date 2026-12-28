from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_

from app.database import get_db
from app.models.account import Account
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.schemas.vehicle import (
  DriverVehicleAvailabilityResponse,
  VehicleResponse,
  VehicleAdminResponse,
)
from app.schemas.user import UserResponse
from app.core.permissions import (
  require_role,
  require_approved_driver,
  require_admin_or_approved_driver,
)
from app.enums import AccountRole, AccountStatus, VehicleActivityStatus
from app.schemas.vehicle_registration import (
  VehicleRegistrationDocumentResponse,
  VehicleRegistrationResponse,
  VehicleRegistrationStatusResponse,
)
from app.services import vehicle_document_storage
from app.services.vehicle_registration import (
  SIGNED_DOCUMENT_EXPIRES_SECONDS,
  get_my_vehicle_registration,
  get_registration_document_path,
  is_vehicle_owner,
  register_vehicle_for_driver,
  resubmit_vehicle_registration,
)
from app.services.driver_vehicle_availability import get_driver_vehicle_availability

router = APIRouter()


@router.post("/mine", response_model=VehicleRegistrationResponse, status_code=status.HTTP_201_CREATED)
def register_my_vehicle(
  plate_number: str = Form(...),
  body_number: str = Form(...),
  body_color: str = Form(...),
  vehicle_type: str = Form(...),
  registry_expiration: str = Form(...),
  document: UploadFile = File(...),
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  return register_vehicle_for_driver(
    db,
    driver_account,
    plate_number=plate_number,
    body_number=body_number,
    body_color=body_color,
    vehicle_type=vehicle_type,
    registry_expiration=registry_expiration,
    document=document,
  )


@router.get("/mine/registration", response_model=VehicleRegistrationStatusResponse)
def get_my_registration(
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  return get_my_vehicle_registration(db, driver_account)


@router.post("/mine/resubmit", response_model=VehicleRegistrationResponse)
def resubmit_my_vehicle_registration(
  plate_number: str | None = Form(default=None),
  body_number: str | None = Form(default=None),
  body_color: str | None = Form(default=None),
  vehicle_type: str | None = Form(default=None),
  registry_expiration: str | None = Form(default=None),
  document: UploadFile | None = File(default=None),
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  return resubmit_vehicle_registration(
    db,
    driver_account,
    plate_number=plate_number,
    body_number=body_number,
    body_color=body_color,
    vehicle_type=vehicle_type,
    registry_expiration=registry_expiration,
    document=document,
  )


@router.get(
  "/{vehicle_id}/registration-document",
  response_model=VehicleRegistrationDocumentResponse,
)
def get_vehicle_registration_document(
  vehicle_id: int,
  response: Response,
  db: Session = Depends(get_db),
  account: Account = Depends(require_admin_or_approved_driver),
):
  if account.role != AccountRole.ADMIN and not is_vehicle_owner(
    db, vehicle_id, account.account_id
  ):
    raise HTTPException(
      status_code=404,
      detail="Vehicle registration document not found.",
    )
  object_path = get_registration_document_path(db, vehicle_id)
  try:
    signed_url = vehicle_document_storage.create_signed_url(
      object_path, expires_in=SIGNED_DOCUMENT_EXPIRES_SECONDS
    )
  except vehicle_document_storage.StorageError:
    raise HTTPException(
      status_code=503,
      detail="Document storage is unavailable.",
    ) from None
  response.headers["Cache-Control"] = "no-store"
  return VehicleRegistrationDocumentResponse(
    url=signed_url,
    expires_in=SIGNED_DOCUMENT_EXPIRES_SECONDS,
  )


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
  response["verification_status"] = vehicle.verification_status
  response["rejection_reason"] = vehicle.rejection_reason
  response["reviewed_at"] = vehicle.reviewed_at
  response["is_listed_for_borrow"] = vehicle.is_listed_for_borrow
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
  return _build_borrowable_vehicles_query(db).all()


def _build_borrowable_vehicles_query(db: Session):
  return (
    db.query(Vehicle)
    .join(User, Vehicle.owner_id == User.user_id)
    .join(Account, User.account_id == Account.account_id)
    .filter(
      Vehicle.activity_status == VehicleActivityStatus.ACTIVE,
      Vehicle.verification_status == "verified",
      Account.status == AccountStatus.ACTIVE,
    )
    .order_by(Vehicle.plate_number.asc())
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


@router.get("/driver/mine/status", response_model=DriverVehicleAvailabilityResponse)
def get_my_vehicle_status(
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  """Return a display-only vehicle state; trip access remains independently checked."""
  return get_driver_vehicle_availability(db, driver_account)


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
