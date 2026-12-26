from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.enums import AccountStatus, AuditAction, VehicleActivityStatus
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.models.vehicle_borrow_request import VehicleBorrowRequest
from app.schemas.borrow_request import (
  BorrowRequestBorrower,
  BorrowRequestCancelled,
  BorrowRequestCreated,
  BorrowRequestDecisionResponse,
  BorrowRequestReturnResponse,
  BorrowRequestConfirmReturnResponse,
  BorrowRequestMineItem,
  BorrowRequestMineResponse,
  BorrowRequestOwner,
  BorrowRequestVehicle,
  IncomingBorrowRequestItem,
  IncomingBorrowRequestResponse,
)
from app.schemas.validators import mask_license_number, philippine_date_from_stored_datetime
from app.services.borrowing_notifications import (
  BorrowingNotificationEvent,
  REQUEST_APPROVED_FOR_BORROWER,
  REQUEST_AUTO_REJECTED_FOR_BORROWER,
  REQUEST_CANCELLED_FOR_OWNER,
  REQUEST_CREATED_FOR_OWNER,
  REQUEST_REJECTED_FOR_BORROWER,
  RETURN_CONFIRMED_FOR_BORROWER,
  RETURN_REQUESTED_FOR_OWNER,
)


BORROW_VEHICLE_NOT_FOUND = "Vehicle not found."
BORROW_REQUEST_NOT_FOUND = "Borrow request not found."
BORROW_OWN_VEHICLE = "You cannot request your own vehicle."
BORROW_VEHICLE_UNAVAILABLE = "Vehicle is not available for borrowing."
BORROWER_OWNS_VEHICLE = "A driver who owns a vehicle cannot request to borrow one."
BORROWER_HAS_ASSIGNMENT = "You already have an assigned vehicle."
BORROWER_HAS_PENDING_REQUEST = "You already have a pending borrow request."
BORROW_REQUEST_NOT_OWNED = "Borrow request not found."
BORROW_REQUEST_NOT_PENDING = "Only pending borrow requests can be reviewed."
BORROW_VEHICLE_REVIEW_UNAVAILABLE = "Vehicle is no longer available for borrowing."
BORROWER_NOT_ELIGIBLE = "The borrower is no longer eligible to borrow a vehicle."
BORROW_AUTO_REJECT_MESSAGE = "Another request was approved for this vehicle."
BORROW_RETURN_NOT_APPROVED = "Only approved borrow requests can be returned."
BORROW_RETURN_ALREADY_REQUESTED = "A return has already been requested for this borrow request."
BORROW_RETURN_ASSIGNMENT_MISSING = "The vehicle assignment is no longer available."
BORROW_RETURN_VEHICLE_BUSY = "The vehicle cannot be returned while it has an incomplete trip or is active."
BORROW_CONFIRM_RETURN_NOT_REQUESTED = "The borrower has not requested a return for this borrow request."
BORROW_CONFIRM_RETURN_ASSIGNMENT_MISSING = "The vehicle assignment is no longer available."


def _vehicle_lock_statement(vehicle_id: int):
  return (
    select(Vehicle)
    .where(Vehicle.vehicle_id == vehicle_id)
    .with_for_update()
    .execution_options(populate_existing=True)
  )


def _borrower_lock_statement(account_id: int):
  return (
    select(User)
    .where(User.account_id == account_id)
    .with_for_update()
    .execution_options(populate_existing=True)
  )


def _borrower_user_lock_statement(user_id: int):
  return (
    select(User)
    .where(User.user_id == user_id)
    .with_for_update()
    .execution_options(populate_existing=True)
  )


def _vehicle_review_lock_statement(vehicle_id: int):
  return (
    select(Vehicle)
    .where(Vehicle.vehicle_id == vehicle_id)
    .with_for_update()
    .execution_options(populate_existing=True)
  )


def _build_borrow_request_claim_statement(
  request_id: int,
  *,
  decision: str,
  owner_message: str | None,
):
  return (
    update(VehicleBorrowRequest)
    .where(
      VehicleBorrowRequest.request_id == request_id,
      VehicleBorrowRequest.status == "pending",
    )
    .values(
      status=decision,
      owner_message=owner_message,
      decided_at=func.now(),
    )
    .returning(VehicleBorrowRequest.request_id, VehicleBorrowRequest.decided_at)
  )


def _build_auto_reject_requests_statement(vehicle_id: int, approved_request_id: int):
  return (
    update(VehicleBorrowRequest)
    .where(
      VehicleBorrowRequest.vehicle_id == vehicle_id,
      VehicleBorrowRequest.request_id != approved_request_id,
      VehicleBorrowRequest.status == "pending",
    )
    .values(
      status="rejected",
      owner_message=BORROW_AUTO_REJECT_MESSAGE,
      decided_at=func.now(),
    )
    .returning(VehicleBorrowRequest.request_id, VehicleBorrowRequest.borrower_id)
  )


def _owner_account_status_statement(owner_user_id: int):
  return (
    select(Account.status)
    .select_from(User)
    .join(Account, User.account_id == Account.account_id)
    .where(User.user_id == owner_user_id)
  )


def _borrower_account_status_statement(account_id: int):
  return select(Account.status).where(Account.account_id == account_id)


def _has_borrower_owned_vehicle_statement(user_id: int):
  return select(exists(select(Vehicle.vehicle_id).where(Vehicle.owner_id == user_id)))


def _has_borrower_assignment_statement(user_id: int):
  return select(
    exists(
      select(VehicleBorrowerAssignment.vehicle_id).where(
        VehicleBorrowerAssignment.borrower_id == user_id
      )
    )
  )


def _has_vehicle_assignment_statement(vehicle_id: int):
  return select(
    exists(
      select(VehicleBorrowerAssignment.vehicle_id).where(
        VehicleBorrowerAssignment.vehicle_id == vehicle_id
      )
    )
  )


def _has_incomplete_vehicle_trip_statement(vehicle_id: int):
  from app.models.trip import Trip

  return select(exists(select(Trip.trip_id).where(
    Trip.vehicle_id == vehicle_id,
    Trip.is_complete.is_(False),
  )))


def _borrow_review_audit(
  *, account_id: int, vehicle_id: int, request_id: int, details: str
) -> AuditLog:
  return _borrow_request_audit(
    account_id=account_id,
    vehicle_id=vehicle_id,
    request_id=request_id,
    action=AuditAction.UPDATE,
    details=details,
  )


def _find_owned_request(db: Session, owner_user_id: int, request_id: int):
  return (
    db.query(VehicleBorrowRequest)
    .populate_existing()
    .join(Vehicle, Vehicle.vehicle_id == VehicleBorrowRequest.vehicle_id)
    .filter(
      VehicleBorrowRequest.request_id == request_id,
      Vehicle.owner_id == owner_user_id,
    )
    .first()
  )


def _lock_review_vehicle(db: Session, vehicle_id: int):
  vehicle = db.execute(_vehicle_review_lock_statement(vehicle_id)).scalars().first()
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_OWNED)
  return vehicle


def _lock_review_borrower(db: Session, borrower_id: int):
  borrower = db.execute(_borrower_user_lock_statement(borrower_id)).scalars().first()
  return borrower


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


def _build_return_request_claim_statement(request_id: int, borrower_id: int):
  return (
    update(VehicleBorrowRequest)
    .where(
      VehicleBorrowRequest.request_id == request_id,
      VehicleBorrowRequest.borrower_id == borrower_id,
      VehicleBorrowRequest.status == "approved",
      VehicleBorrowRequest.return_requested_at.is_(None),
    )
    .values(return_requested_at=func.now())
    .returning(VehicleBorrowRequest.request_id, VehicleBorrowRequest.return_requested_at)
  )


def _build_confirm_return_claim_statement(
  request_id: int, vehicle_id: int, owner_id: int, *, return_note: str | None
):
  return (
    update(VehicleBorrowRequest)
    .where(
      VehicleBorrowRequest.request_id == request_id,
      VehicleBorrowRequest.vehicle_id == vehicle_id,
      exists(
        select(Vehicle.vehicle_id).where(
          Vehicle.vehicle_id == vehicle_id,
          Vehicle.owner_id == owner_id,
        )
      ),
      VehicleBorrowRequest.status == "approved",
      VehicleBorrowRequest.return_requested_at.is_not(None),
    )
    .values(status="ended", ended_at=func.now(), return_note=return_note)
    .returning(VehicleBorrowRequest.request_id, VehicleBorrowRequest.ended_at)
  )


def _build_return_assignment_delete_statement(
  vehicle_id: int, borrower_id: int, request_id: int
):
  return (
    delete(VehicleBorrowerAssignment)
    .where(
      VehicleBorrowerAssignment.vehicle_id == vehicle_id,
      VehicleBorrowerAssignment.borrower_id == borrower_id,
      VehicleBorrowerAssignment.request_id == request_id,
    )
    .returning(
      VehicleBorrowerAssignment.vehicle_id,
      VehicleBorrowerAssignment.borrower_id,
      VehicleBorrowerAssignment.request_id,
    )
  )


def _has_return_assignment_statement(vehicle_id: int, borrower_id: int, request_id: int):
  return select(
    exists(
      select(VehicleBorrowerAssignment.vehicle_id).where(
        VehicleBorrowerAssignment.vehicle_id == vehicle_id,
        VehicleBorrowerAssignment.borrower_id == borrower_id,
        VehicleBorrowerAssignment.request_id == request_id,
      )
    )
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


def _user_notification_event(
  recipient_user_id: int, request_id: int, message: str
) -> BorrowingNotificationEvent:
  return {
    "recipient_user_id": recipient_user_id,
    "recipient_vehicle_id": None,
    "request_id": request_id,
    "message": message,
  }


def _vehicle_owner_notification_event(
  vehicle_id: int, request_id: int, message: str
) -> BorrowingNotificationEvent:
  return {
    "recipient_user_id": None,
    "recipient_vehicle_id": vehicle_id,
    "request_id": request_id,
    "message": message,
  }


def create_borrow_request(
  db: Session,
  borrower_account: Account,
  *,
  vehicle_id: int,
  notification_events: list[BorrowingNotificationEvent] | None = None,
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
  owner_user_id = vehicle.owner_id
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
    if notification_events is not None:
      notification_events.append(
        _user_notification_event(owner_user_id, request_id, REQUEST_CREATED_FOR_OWNER)
      )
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
  notification_events: list[BorrowingNotificationEvent] | None = None,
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
    cancelled_vehicle_id = request.vehicle_id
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
    if notification_events is not None:
      notification_events.append(
        _vehicle_owner_notification_event(
          cancelled_vehicle_id, request_id, REQUEST_CANCELLED_FOR_OWNER
        )
      )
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


def _review_request_context(db: Session, owner_account: Account, request_id: int):
  owner = db.query(User).filter(User.account_id == owner_account.account_id).first()
  if owner is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_OWNED)
  request = _find_owned_request(db, owner.user_id, request_id)
  if request is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_OWNED)
  return owner, request


def approve_borrow_request(
  db: Session,
  owner_account: Account,
  *,
  request_id: int,
  owner_message: str | None,
  notification_events: list[BorrowingNotificationEvent] | None = None,
) -> BorrowRequestDecisionResponse:
  owner, initial_request = _review_request_context(db, owner_account, request_id)
  vehicle = _lock_review_vehicle(db, initial_request.vehicle_id)
  borrower = _lock_review_borrower(db, initial_request.borrower_id)
  try:
    request = _find_owned_request(db, owner.user_id, request_id)
    if request is None:
      raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_OWNED)
    if request.status != "pending":
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_REQUEST_NOT_PENDING)
    if vehicle.owner_id != owner.user_id or not vehicle.is_listed_for_borrow or vehicle.verification_status != "verified":
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_VEHICLE_REVIEW_UNAVAILABLE)
    owner_account_status = db.execute(_owner_account_status_statement(owner.user_id)).scalar_one_or_none()
    has_vehicle_assignment = db.execute(
      _has_vehicle_assignment_statement(vehicle.vehicle_id)
    ).scalar_one()
    has_incomplete_trip = db.execute(
      _has_incomplete_vehicle_trip_statement(vehicle.vehicle_id)
    ).scalar_one()
    if (
      owner_account_status != AccountStatus.ACTIVE
      or has_vehicle_assignment
      or has_incomplete_trip
    ):
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_VEHICLE_REVIEW_UNAVAILABLE)
    if borrower is None:
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROWER_NOT_ELIGIBLE)
    borrower_account_status = db.execute(
      _borrower_account_status_statement(borrower.account_id)
    ).scalar_one_or_none()
    has_owned_vehicle = db.execute(
      _has_borrower_owned_vehicle_statement(borrower.user_id)
    ).scalar_one()
    has_borrower_assignment = db.execute(
      _has_borrower_assignment_statement(borrower.user_id)
    ).scalar_one()
    if (
      borrower_account_status != AccountStatus.ACTIVE
      or borrower.application_status != "approved"
      or has_owned_vehicle
      or has_borrower_assignment
    ):
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROWER_NOT_ELIGIBLE)

    claim = db.execute(
      _build_borrow_request_claim_statement(
        request_id,
        decision="approved",
        owner_message=owner_message,
      )
    ).first()
    if claim is None:
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_REQUEST_NOT_PENDING)
    decided_at = claim.decided_at
    approved_borrower_user_id = borrower.user_id

    auto_rejected_rows = db.execute(
      _build_auto_reject_requests_statement(vehicle.vehicle_id, request_id)
    ).mappings().all()
    auto_rejected_ids = [row["request_id"] for row in auto_rejected_rows]
    db.add(
      VehicleBorrowerAssignment(
        vehicle_id=vehicle.vehicle_id,
        borrower_id=borrower.user_id,
        request_id=request_id,
      )
    )
    vehicle.is_listed_for_borrow = False
    db.add(
      _borrow_review_audit(
        account_id=owner_account.account_id,
        vehicle_id=vehicle.vehicle_id,
        request_id=request_id,
        details="Borrow request approved",
      )
    )
    for rejected_id in auto_rejected_ids:
      db.add(
        _borrow_review_audit(
          account_id=owner_account.account_id,
          vehicle_id=vehicle.vehicle_id,
          request_id=rejected_id,
          details="Borrow request auto-rejected after another request was approved",
        )
      )
    db.flush()
    db.commit()
    if notification_events is not None:
      notification_events.append(
        _user_notification_event(
          approved_borrower_user_id, request_id, REQUEST_APPROVED_FOR_BORROWER
        )
      )
      notification_events.extend(
        _user_notification_event(
          row["borrower_id"], row["request_id"], REQUEST_AUTO_REJECTED_FOR_BORROWER
        )
        for row in auto_rejected_rows
      )
  except HTTPException:
    db.rollback()
    raise
  except IntegrityError as exc:
    db.rollback()
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail="The borrow request could not be approved because the vehicle or borrower is no longer available.",
    ) from exc
  except Exception:
    db.rollback()
    raise

  return BorrowRequestDecisionResponse(
    request_id=request_id,
    status="approved",
    decided_at=decided_at,
  )


def reject_borrow_request(
  db: Session,
  owner_account: Account,
  *,
  request_id: int,
  owner_message: str,
  notification_events: list[BorrowingNotificationEvent] | None = None,
) -> BorrowRequestDecisionResponse:
  owner, initial_request = _review_request_context(db, owner_account, request_id)
  vehicle = _lock_review_vehicle(db, initial_request.vehicle_id)
  try:
    request = _find_owned_request(db, owner.user_id, request_id)
    if request is None:
      raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_OWNED)
    if vehicle.owner_id != owner.user_id:
      raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_OWNED)
    claim = db.execute(
      _build_borrow_request_claim_statement(
        request_id,
        decision="rejected",
        owner_message=owner_message,
      )
    ).first()
    if claim is None:
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_REQUEST_NOT_PENDING)
    decided_at = claim.decided_at
    rejected_borrower_user_id = request.borrower_id
    db.add(
      _borrow_review_audit(
        account_id=owner_account.account_id,
        vehicle_id=vehicle.vehicle_id,
        request_id=request_id,
        details="Borrow request rejected",
      )
    )
    db.commit()
    if notification_events is not None:
      notification_events.append(
        _user_notification_event(
          rejected_borrower_user_id, request_id, REQUEST_REJECTED_FOR_BORROWER
        )
      )
  except HTTPException:
    db.rollback()
    raise
  except IntegrityError as exc:
    db.rollback()
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_REQUEST_NOT_PENDING) from exc
  except Exception:
    db.rollback()
    raise
  return BorrowRequestDecisionResponse(
    request_id=request_id,
    status="rejected",
    decided_at=decided_at,
  )


def _lock_return_vehicle(db: Session, vehicle_id: int):
  vehicle = db.execute(_vehicle_lock_statement(vehicle_id)).scalars().first()
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_FOUND)
  return vehicle


def _find_return_request(db: Session, request_id: int):
  return (
    db.query(VehicleBorrowRequest)
    .populate_existing()
    .filter(VehicleBorrowRequest.request_id == request_id)
    .first()
  )


def _ensure_vehicle_not_in_use(db: Session, vehicle: Vehicle) -> None:
  has_incomplete_trip = db.execute(
    _has_incomplete_vehicle_trip_statement(vehicle.vehicle_id)
  ).scalar_one()
  if has_incomplete_trip or vehicle.activity_status in (
    VehicleActivityStatus.ON_ROUTE,
    VehicleActivityStatus.LOADING,
  ):
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_RETURN_VEHICLE_BUSY)


def request_borrow_return(
  db: Session,
  borrower_account: Account,
  *,
  request_id: int,
  notification_events: list[BorrowingNotificationEvent] | None = None,
) -> BorrowRequestReturnResponse:
  borrower = db.query(User).filter(User.account_id == borrower_account.account_id).first()
  if borrower is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_FOUND)
  initial_request = _find_return_request(db, request_id)
  if initial_request is None or initial_request.borrower_id != borrower.user_id:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_FOUND)

  try:
    vehicle = _lock_return_vehicle(db, initial_request.vehicle_id)
    request = _find_return_request(db, request_id)
    if request is None or request.borrower_id != borrower.user_id:
      raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_FOUND)
    if request.status != "approved":
      raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"Only approved borrow requests can be returned (current status: {request.status}).",
      )
    if request.return_requested_at is not None:
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_RETURN_ALREADY_REQUESTED)
    has_assignment = db.execute(
      _has_return_assignment_statement(vehicle.vehicle_id, borrower.user_id, request_id)
    ).scalar_one()
    if not has_assignment:
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_RETURN_ASSIGNMENT_MISSING)
    _ensure_vehicle_not_in_use(db, vehicle)

    claim = db.execute(
      _build_return_request_claim_statement(request_id, borrower.user_id)
    ).first()
    if claim is None:
      current = _find_return_request(db, request_id)
      if current is None or current.borrower_id != borrower.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_FOUND)
      if current.status != "approved":
        detail = f"Only approved borrow requests can be returned (current status: {current.status})."
      else:
        detail = BORROW_RETURN_ALREADY_REQUESTED
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)

    return_requested_at = claim.return_requested_at
    owner_vehicle_id = vehicle.vehicle_id
    db.add(
      _borrow_request_audit(
        account_id=borrower_account.account_id,
        vehicle_id=vehicle.vehicle_id,
        request_id=request_id,
        action=AuditAction.UPDATE,
        details="Borrower requested vehicle return",
      )
    )
    db.commit()
    if notification_events is not None:
      notification_events.append(
        _vehicle_owner_notification_event(
          owner_vehicle_id, request_id, RETURN_REQUESTED_FOR_OWNER
        )
      )
  except HTTPException:
    db.rollback()
    raise
  except Exception:
    db.rollback()
    raise

  return BorrowRequestReturnResponse(
    request_id=request_id,
    status="approved",
    return_requested_at=return_requested_at,
  )


def confirm_borrow_return(
  db: Session,
  owner_account: Account,
  *,
  request_id: int,
  note: str | None,
  notification_events: list[BorrowingNotificationEvent] | None = None,
) -> BorrowRequestConfirmReturnResponse:
  initial_request = _find_return_request(db, request_id)
  if initial_request is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_OWNED)

  try:
    vehicle = _lock_return_vehicle(db, initial_request.vehicle_id)
    request = _find_return_request(db, request_id)
    owner_user_id = _owner_user_id(db, owner_account)
    if request is None or vehicle.owner_id != owner_user_id:
      raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_OWNED)
    if request.status != "approved":
      raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=f"Only approved borrow requests can be confirmed (current status: {request.status}).",
      )
    if request.return_requested_at is None:
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_CONFIRM_RETURN_NOT_REQUESTED)
    _ensure_vehicle_not_in_use(db, vehicle)

    claim = db.execute(
      _build_confirm_return_claim_statement(
        request_id, vehicle.vehicle_id, owner_user_id, return_note=note
      )
    ).first()
    if claim is None:
      current = _find_return_request(db, request_id)
      if current is None or vehicle.owner_id != owner_user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=BORROW_REQUEST_NOT_OWNED)
      if current.status != "approved":
        detail = f"Only approved borrow requests can be confirmed (current status: {current.status})."
      elif current.return_requested_at is None:
        detail = BORROW_CONFIRM_RETURN_NOT_REQUESTED
      else:
        detail = "The borrow request return could not be confirmed. Please retry."
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)

    ended_at = claim.ended_at
    returned_borrower_user_id = request.borrower_id
    deleted_assignment = db.execute(
      _build_return_assignment_delete_statement(
        vehicle.vehicle_id, request.borrower_id, request_id
      )
    ).first()
    if deleted_assignment is None:
      raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BORROW_CONFIRM_RETURN_ASSIGNMENT_MISSING)
    db.add(
      _borrow_request_audit(
        account_id=owner_account.account_id,
        vehicle_id=vehicle.vehicle_id,
        request_id=request_id,
        action=AuditAction.UPDATE,
        details="Vehicle return confirmed",
      )
    )
    db.commit()
    if notification_events is not None:
      notification_events.append(
        _user_notification_event(
          returned_borrower_user_id, request_id, RETURN_CONFIRMED_FOR_BORROWER
        )
      )
  except HTTPException:
    db.rollback()
    raise
  except Exception:
    db.rollback()
    raise

  return BorrowRequestConfirmReturnResponse(
    request_id=request_id,
    status="ended",
    ended_at=ended_at,
    return_note=note,
  )


def _owner_user_id(db: Session, owner_account: Account) -> int | None:
  owner = db.query(User).filter(User.account_id == owner_account.account_id).first()
  return owner.user_id if owner is not None else None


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
      VehicleBorrowRequest.return_requested_at.label("return_requested_at"),
      VehicleBorrowRequest.ended_at.label("ended_at"),
      VehicleBorrowRequest.return_note.label("return_note"),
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
        return_requested_at=row.get("return_requested_at"),
        ended_at=row.get("ended_at"),
        return_note=row.get("return_note"),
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
      VehicleBorrowRequest.vehicle_id.label("vehicle_id"),
      VehicleBorrowRequest.status.label("status"),
      VehicleBorrowRequest.created_at.label("created_at"),
      VehicleBorrowRequest.decided_at.label("decided_at"),
      VehicleBorrowRequest.owner_message.label("owner_message"),
      VehicleBorrowRequest.return_requested_at.label("return_requested_at"),
      VehicleBorrowRequest.ended_at.label("ended_at"),
      VehicleBorrowRequest.return_note.label("return_note"),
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
        vehicle_id=row["vehicle_id"],
        status=row["status"],
        created_at=row["created_at"],
        decided_at=row["decided_at"],
        owner_message=row["owner_message"],
        return_requested_at=row.get("return_requested_at"),
        ended_at=row.get("ended_at"),
        return_note=row.get("return_note"),
        borrower=borrower,
      )
    )
  return IncomingBorrowRequestResponse(items=items, total=total, page=page, limit=limit)
