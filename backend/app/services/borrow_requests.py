from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.enums import AccountStatus, AuditAction
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.models.vehicle_borrow_request import VehicleBorrowRequest
from app.schemas.borrow_request import (
  BorrowRequestBorrower,
  BorrowRequestCancelled,
  BorrowRequestCreated,
  BorrowRequestMineItem,
  BorrowRequestMineResponse,
  BorrowRequestOwner,
  BorrowRequestVehicle,
  IncomingBorrowRequestItem,
  IncomingBorrowRequestResponse,
)
from app.schemas.validators import mask_license_number, philippine_date_from_stored_datetime


BORROW_VEHICLE_NOT_FOUND = "Vehicle not found."
BORROW_REQUEST_NOT_FOUND = "Borrow request not found."
BORROW_OWN_VEHICLE = "You cannot request your own vehicle."
BORROW_VEHICLE_UNAVAILABLE = "Vehicle is not available for borrowing."
BORROWER_OWNS_VEHICLE = "A driver who owns a vehicle cannot request to borrow one."
BORROWER_HAS_ASSIGNMENT = "You already have an assigned vehicle."
BORROWER_HAS_PENDING_REQUEST = "You already have a pending borrow request."


def _vehicle_lock_statement(vehicle_id: int):
  return select(Vehicle).where(Vehicle.vehicle_id == vehicle_id).with_for_update()


def _borrower_lock_statement(account_id: int):
  return select(User).where(User.account_id == account_id).with_for_update()


def _cancel_borrow_request_statement(request_id: int, borrower_id: int):
  return (
    update(VehicleBorrowRequest)
    .where(
      VehicleBorrowRequest.request_id == request_id,
      VehicleBorrowRequest.borrower_id == borrower_id,
      VehicleBorrowRequest.status == "pending",
    )
    .values(status="cancelled", decided_at=func.now())
    .returning(VehicleBorrowRequest.request_id)
  )


def _borrow_request_audit(
  *,
  account_id: int,
  vehicle_id: int,
  request_id: int,
  action: AuditAction,
  details: str,
) -> AuditLog:
  return AuditLog(
    actor_id=account_id,
    actor_type="account",
    action=action,
    target_table="vehicle_borrow_requests",
    target_id=request_id,
    details=details,
    context={
      "account_id": account_id,
      "vehicle_id": vehicle_id,
      "request_id": request_id,
    },
  )


def create_borrow_request(
  db: Session,
  borrower_account: Account,
  *,
  vehicle_id: int,
) -> BorrowRequestCreated:
  # Lock order is deliberate: vehicle first, then the caller's user row.
  vehicle = db.execute(_vehicle_lock_statement(vehicle_id)).scalars().first()
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_VEHICLE_NOT_FOUND)

  borrower = db.execute(_borrower_lock_statement(borrower_account.account_id)).scalars().first()
  if borrower is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Driver profile not found.")

  if vehicle.owner_id == borrower.user_id:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_OWN_VEHICLE)

  assignment_for_vehicle = (
    db.query(VehicleBorrowerAssignment)
    .filter(VehicleBorrowerAssignment.vehicle_id == vehicle.vehicle_id)
    .first()
  )
  owner_status = db.execute(
    select(Account.status)
    .select_from(User)
    .join(Account, User.account_id == Account.account_id)
    .where(User.user_id == vehicle.owner_id)
  ).scalar_one_or_none()
  vehicle_available = (
    vehicle.is_listed_for_borrow
    and vehicle.verification_status == "verified"
    and assignment_for_vehicle is None
    and owner_status == AccountStatus.ACTIVE
  )
  if not vehicle_available:
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail=BORROW_VEHICLE_UNAVAILABLE,
    )

  if db.query(Vehicle.vehicle_id).filter(Vehicle.owner_id == borrower.user_id).first() is not None:
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROWER_OWNS_VEHICLE)

  if (
    db.query(VehicleBorrowerAssignment)
    .filter(VehicleBorrowerAssignment.borrower_id == borrower.user_id)
    .first()
    is not None
  ):
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROWER_HAS_ASSIGNMENT)

  if (
    db.query(VehicleBorrowRequest)
    .filter(
      VehicleBorrowRequest.borrower_id == borrower.user_id,
      VehicleBorrowRequest.status == "pending",
    )
    .first()
    is not None
  ):
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail=BORROWER_HAS_PENDING_REQUEST,
    )

  request = VehicleBorrowRequest(
    vehicle_id=vehicle.vehicle_id,
    borrower_id=borrower.user_id,
    status="pending",
  )
  try:
    db.add(request)
    db.flush()
    request_id = request.request_id
    created_at = request.created_at
    db.add(
      _borrow_request_audit(
        account_id=borrower_account.account_id,
        vehicle_id=vehicle.vehicle_id,
        request_id=request_id,
        action=AuditAction.CREATE,
        details="Borrow request created",
      )
    )
    db.commit()
  except IntegrityError as exc:
    db.rollback()
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail=BORROWER_HAS_PENDING_REQUEST,
    ) from exc
  except Exception:
    db.rollback()
    raise

  return BorrowRequestCreated(
    request_id=request_id,
    vehicle_id=vehicle.vehicle_id,
    status="pending",
    created_at=created_at,
  )


def cancel_borrow_request(
  db: Session,
  borrower_account: Account,
  *,
  request_id: int,
) -> BorrowRequestCancelled:
  borrower = db.query(User).filter(User.account_id == borrower_account.account_id).first()
  if borrower is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_FOUND)

  try:
    claimed_id = db.execute(
      _cancel_borrow_request_statement(request_id, borrower.user_id)
    ).scalar_one_or_none()
    if claimed_id is None:
      existing = (
        db.query(VehicleBorrowRequest)
        .filter(VehicleBorrowRequest.request_id == request_id)
        .first()
      )
      if existing is None or existing.borrower_id != borrower.user_id:
        raise HTTPException(
          status_code=status.HTTP_404_NOT_FOUND,
          detail=BORROW_REQUEST_NOT_FOUND,
        )
      raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=(
          "Only pending borrow requests can be cancelled "
          f"(current status: {existing.status})."
        ),
      )

    request = (
      db.query(VehicleBorrowRequest)
      .filter(VehicleBorrowRequest.request_id == request_id)
      .first()
    )
    decided_at = request.decided_at
    db.add(
      _borrow_request_audit(
        account_id=borrower_account.account_id,
        vehicle_id=request.vehicle_id,
        request_id=request_id,
        action=AuditAction.UPDATE,
        details="Borrow request cancelled",
      )
    )
    db.commit()
  except HTTPException:
    db.rollback()
    raise
  except Exception:
    db.rollback()
    raise

  return BorrowRequestCancelled(
    request_id=request_id,
    status="cancelled",
    decided_at=decided_at,
  )


def _build_mine_statements(borrower_id: int, *, page: int, limit: int):
  base = (
    select(VehicleBorrowRequest.request_id)
    .where(VehicleBorrowRequest.borrower_id == borrower_id)
  )
  count_statement = select(func.count()).select_from(base.subquery())
  page_statement = (
    select(
      VehicleBorrowRequest.request_id.label("request_id"),
      VehicleBorrowRequest.status.label("status"),
      VehicleBorrowRequest.created_at.label("created_at"),
      VehicleBorrowRequest.decided_at.label("decided_at"),
      VehicleBorrowRequest.owner_message.label("owner_message"),
      Vehicle.vehicle_id.label("vehicle_id"),
      Vehicle.plate_number.label("plate_number"),
      Vehicle.body_color.label("body_color"),
      Vehicle.vehicle_type.label("vehicle_type"),
      Vehicle.pickup_location.label("pickup_location"),
      User.first_name.label("owner_first_name"),
      User.last_name.label("owner_last_name"),
      User.contact_number.label("owner_contact_number"),
    )
    .select_from(VehicleBorrowRequest)
    .join(Vehicle, Vehicle.vehicle_id == VehicleBorrowRequest.vehicle_id)
    .join(User, Vehicle.owner_id == User.user_id)
    .where(VehicleBorrowRequest.borrower_id == borrower_id)
    .order_by(VehicleBorrowRequest.created_at.desc(), VehicleBorrowRequest.request_id.desc())
    .limit(limit)
    .offset((page - 1) * limit)
  )
  return page_statement, count_statement


def list_my_borrow_requests(
  db: Session,
  borrower_account: Account,
  *,
  page: int,
  limit: int,
) -> BorrowRequestMineResponse:
  borrower = db.query(User).filter(User.account_id == borrower_account.account_id).first()
  if borrower is None:
    return BorrowRequestMineResponse(items=[], total=0, page=page, limit=limit)

  page_statement, count_statement = _build_mine_statements(
    borrower.user_id,
    page=page,
    limit=limit,
  )
  rows = db.execute(page_statement).mappings().all()
  total = db.execute(count_statement).scalar_one()
  items = []
  for row in rows:
    approved = row["status"] == "approved"
    owner = None
    if approved:
      owner = BorrowRequestOwner(
        name=f"{row['owner_first_name']} {row['owner_last_name']}",
        contact_number=row["owner_contact_number"],
      )
    items.append(
      BorrowRequestMineItem(
        request_id=row["request_id"],
        status=row["status"],
        created_at=row["created_at"],
        decided_at=row["decided_at"],
        owner_message=row["owner_message"],
        vehicle=BorrowRequestVehicle(
          vehicle_id=row["vehicle_id"],
          plate_number=row["plate_number"],
          body_color=row["body_color"],
          vehicle_type=row["vehicle_type"],
          pickup_location=row["pickup_location"],
        ),
        owner=owner,
      )
    )
  return BorrowRequestMineResponse(items=items, total=total, page=page, limit=limit)


def _build_incoming_statements(
  owner_id: int,
  *,
  request_status: str,
  page: int,
  limit: int,
):
  base = (
    select(VehicleBorrowRequest.request_id)
    .join(Vehicle, Vehicle.vehicle_id == VehicleBorrowRequest.vehicle_id)
    .where(Vehicle.owner_id == owner_id)
  )
  if request_status != "all":
    base = base.where(VehicleBorrowRequest.status == request_status)
  count_statement = select(func.count()).select_from(base.subquery())
  page_statement = (
    select(
      VehicleBorrowRequest.request_id.label("request_id"),
      VehicleBorrowRequest.status.label("status"),
      VehicleBorrowRequest.created_at.label("created_at"),
      VehicleBorrowRequest.decided_at.label("decided_at"),
      VehicleBorrowRequest.owner_message.label("owner_message"),
      User.first_name.label("borrower_first_name"),
      User.last_name.label("borrower_last_name"),
      User.contact_number.label("borrower_contact_number"),
      User.license_num.label("borrower_license_num"),
      User.license_expiry.label("borrower_license_expiry"),
    )
    .select_from(VehicleBorrowRequest)
    .join(Vehicle, Vehicle.vehicle_id == VehicleBorrowRequest.vehicle_id)
    .join(User, User.user_id == VehicleBorrowRequest.borrower_id)
    .where(Vehicle.owner_id == owner_id)
  )
  if request_status != "all":
    page_statement = page_statement.where(VehicleBorrowRequest.status == request_status)
  page_statement = (
    page_statement
    .order_by(VehicleBorrowRequest.created_at.asc(), VehicleBorrowRequest.request_id.asc())
    .limit(limit)
    .offset((page - 1) * limit)
  )
  return page_statement, count_statement


def list_incoming_borrow_requests(
  db: Session,
  owner_account: Account,
  *,
  request_status: str,
  page: int,
  limit: int,
) -> IncomingBorrowRequestResponse:
  owner = db.query(User).filter(User.account_id == owner_account.account_id).first()
  if owner is None:
    return IncomingBorrowRequestResponse(items=[], total=0, page=page, limit=limit)

  page_statement, count_statement = _build_incoming_statements(
    owner.user_id,
    request_status=request_status,
    page=page,
    limit=limit,
  )
  rows = db.execute(page_statement).mappings().all()
  total = db.execute(count_statement).scalar_one()
  items = []
  for row in rows:
    borrower = None
    if row["status"] in ("pending", "approved"):
      borrower = BorrowRequestBorrower(
        first_name=row["borrower_first_name"],
        last_name=row["borrower_last_name"],
        contact_number=row["borrower_contact_number"],
        license_number_masked=mask_license_number(row["borrower_license_num"]),
        license_expiry_date=philippine_date_from_stored_datetime(
          row["borrower_license_expiry"]
        ),
      )
    items.append(
      IncomingBorrowRequestItem(
        request_id=row["request_id"],
        status=row["status"],
        created_at=row["created_at"],
        decided_at=row["decided_at"],
        owner_message=row["owner_message"],
        borrower=borrower,
      )
    )
  return IncomingBorrowRequestResponse(items=items, total=total, page=page, limit=limit)
