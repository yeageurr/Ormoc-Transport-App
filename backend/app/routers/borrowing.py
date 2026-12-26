from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.core.permissions import get_driver_profile, require_approved_driver
from app.database import get_db
from app.models.account import Account
from app.schemas.vehicle_borrowing import (
  OwnedVehicleResponse,
  VehicleListingRequest,
  VehicleListingResponse,
  VehiclePoolResponse,
)
from app.schemas.borrow_request import (
  BorrowRequestCreate,
  BorrowRequestCreated,
  BorrowRequestCancelled,
  BorrowRequestMineResponse,
  BorrowRequestStatusFilter,
  BorrowRequestDecision,
  BorrowRequestDecisionResponse,
  BorrowRequestReject,
  BorrowRequestReturnConfirmed,
  BorrowRequestReturnResponse,
  BorrowRequestConfirmReturnResponse,
  IncomingBorrowRequestResponse,
)
from app.services.borrow_requests import (
  cancel_borrow_request,
  create_borrow_request,
  list_incoming_borrow_requests,
  list_my_borrow_requests,
  approve_borrow_request,
  reject_borrow_request,
  request_borrow_return,
  confirm_borrow_return,
)
from app.services.vehicle_borrowing import (
  get_my_owned_vehicle,
  list_owned_vehicle,
  list_vehicle_pool,
  unlist_owned_vehicle,
)
from app.services.borrowing_notifications import (
  BorrowingNotificationEvent,
  dispatch_borrowing_notifications,
)


router = APIRouter()


def _schedule_borrowing_notifications(
  background_tasks: BackgroundTasks,
  events: list[BorrowingNotificationEvent],
) -> None:
  if events:
    background_tasks.add_task(dispatch_borrowing_notifications, list(events))


@router.get("/vehicles/mine", response_model=OwnedVehicleResponse)
def get_my_owned_vehicle_endpoint(
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  return get_my_owned_vehicle(db, driver_account)


@router.put("/vehicles/mine/listing", response_model=VehicleListingResponse)
def list_my_vehicle_for_borrowing(
  payload: VehicleListingRequest,
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  return list_owned_vehicle(
    db,
    driver_account,
    pickup_location=payload.pickup_location,
  )


@router.delete("/vehicles/mine/listing", response_model=VehicleListingResponse)
def unlist_my_vehicle_from_borrowing(
  background_tasks: BackgroundTasks,
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  events: list[BorrowingNotificationEvent] = []
  response = unlist_owned_vehicle(db, driver_account, notification_events=events)
  _schedule_borrowing_notifications(background_tasks, events)
  return response


@router.get("/pool", response_model=VehiclePoolResponse)
def get_vehicle_pool(
  page: Annotated[int, Query(ge=1)] = 1,
  limit: Annotated[int, Query(ge=1, le=200)] = 50,
  db: Session = Depends(get_db),
  driver_account: Account = Depends(require_approved_driver),
):
  driver = get_driver_profile(db, driver_account)
  return list_vehicle_pool(
    db,
    caller_user_id=driver.user_id,
    page=page,
    limit=limit,
  )


@router.post(
  "/requests",
  response_model=BorrowRequestCreated,
  status_code=status.HTTP_201_CREATED,
)
def create_my_borrow_request(
  payload: BorrowRequestCreate,
  background_tasks: BackgroundTasks,
  db: Session = Depends(get_db),
  borrower_account: Account = Depends(require_approved_driver),
):
  events: list[BorrowingNotificationEvent] = []
  response = create_borrow_request(
    db, borrower_account, vehicle_id=payload.vehicle_id, notification_events=events
  )
  _schedule_borrowing_notifications(background_tasks, events)
  return response


@router.post(
  "/requests/{request_id}/cancel",
  response_model=BorrowRequestCancelled,
)
def cancel_my_borrow_request(
  background_tasks: BackgroundTasks,
  request_id: int = Path(ge=1),
  db: Session = Depends(get_db),
  borrower_account: Account = Depends(require_approved_driver),
):
  events: list[BorrowingNotificationEvent] = []
  response = cancel_borrow_request(
    db, borrower_account, request_id=request_id, notification_events=events
  )
  _schedule_borrowing_notifications(background_tasks, events)
  return response


@router.get("/requests/mine", response_model=BorrowRequestMineResponse)
def get_my_borrow_requests(
  page: int = Query(default=1, ge=1),
  limit: int = Query(default=50, ge=1, le=200),
  db: Session = Depends(get_db),
  borrower_account: Account = Depends(require_approved_driver),
):
  return list_my_borrow_requests(
    db,
    borrower_account,
    page=page,
    limit=limit,
  )


@router.get("/requests/incoming", response_model=IncomingBorrowRequestResponse)
def get_incoming_borrow_requests(
  request_status: BorrowRequestStatusFilter = Query(default="pending", alias="status"),
  page: int = Query(default=1, ge=1),
  limit: int = Query(default=50, ge=1, le=200),
  db: Session = Depends(get_db),
  owner_account: Account = Depends(require_approved_driver),
):
  return list_incoming_borrow_requests(
    db,
    owner_account,
    request_status=request_status,
    page=page,
    limit=limit,
  )


@router.post(
  "/requests/{request_id}/approve",
  response_model=BorrowRequestDecisionResponse,
)
def approve_my_incoming_borrow_request(
  background_tasks: BackgroundTasks,
  request_id: int = Path(ge=1),
  payload: BorrowRequestDecision | None = None,
  db: Session = Depends(get_db),
  owner_account: Account = Depends(require_approved_driver),
):
  events: list[BorrowingNotificationEvent] = []
  response = approve_borrow_request(
    db,
    owner_account,
    request_id=request_id,
    owner_message=payload.owner_message if payload is not None else None,
    notification_events=events,
  )
  _schedule_borrowing_notifications(background_tasks, events)
  return response


@router.post(
  "/requests/{request_id}/reject",
  response_model=BorrowRequestDecisionResponse,
)
def reject_my_incoming_borrow_request(
  payload: BorrowRequestReject,
  background_tasks: BackgroundTasks,
  request_id: int = Path(ge=1),
  db: Session = Depends(get_db),
  owner_account: Account = Depends(require_approved_driver),
):
  events: list[BorrowingNotificationEvent] = []
  response = reject_borrow_request(
    db,
    owner_account,
    request_id=request_id,
    owner_message=payload.owner_message,
    notification_events=events,
  )
  _schedule_borrowing_notifications(background_tasks, events)
  return response


@router.post(
  "/requests/{request_id}/return",
  response_model=BorrowRequestReturnResponse,
)
def return_my_borrowed_vehicle(
  background_tasks: BackgroundTasks,
  request_id: int = Path(ge=1),
  db: Session = Depends(get_db),
  borrower_account: Account = Depends(require_approved_driver),
):
  events: list[BorrowingNotificationEvent] = []
  response = request_borrow_return(
    db, borrower_account, request_id=request_id, notification_events=events
  )
  _schedule_borrowing_notifications(background_tasks, events)
  return response


@router.post(
  "/requests/{request_id}/confirm-return",
  response_model=BorrowRequestConfirmReturnResponse,
)
def confirm_my_borrowed_vehicle_return(
  background_tasks: BackgroundTasks,
  request_id: int = Path(ge=1),
  payload: BorrowRequestReturnConfirmed | None = None,
  db: Session = Depends(get_db),
  owner_account: Account = Depends(require_approved_driver),
):
  events: list[BorrowingNotificationEvent] = []
  response = confirm_borrow_return(
    db,
    owner_account,
    request_id=request_id,
    note=payload.note if payload is not None else None,
    notification_events=events,
  )
  _schedule_borrowing_notifications(background_tasks, events)
  return response
