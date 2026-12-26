from fastapi import HTTPException, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import and_, exists, func, select, update
from sqlalchemy.orm import Session, aliased

from app.enums import AccountStatus, AuditAction
from app.models.account import Account
from app.models.audit_log import AuditLog
from app.models.destinations import Destination
from app.models.route import Route
from app.models.terminal import Terminal
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.models.vehicle_borrow_request import VehicleBorrowRequest
from app.schemas.vehicle_borrowing import (
  OwnedVehicleItem,
  OwnedVehicleLentOut,
  OwnedVehicleResponse,
  VehicleBorrowRoute,
  VehicleListingRequest,
  VehicleListingResponse,
  VehiclePoolItem,
  VehiclePoolResponse,
)
from app.services.borrowing_notifications import (
  BorrowingNotificationEvent,
  REQUEST_AUTO_CANCELLED_FOR_BORROWER,
)
from app.core.permissions import get_driver_profile


VEHICLE_NOT_FOUND = "Vehicle not found."
VEHICLE_NOT_VERIFIED = "Only a verified vehicle can be listed."
VEHICLE_IS_LENT_OUT = "A lent vehicle cannot be listed or unlisted."
VEHICLE_HAS_INCOMPLETE_TRIP = "A vehicle with an incomplete trip cannot be listed."
OWNER_HAS_MULTIPLE_VEHICLES = "Multiple owned vehicles were found for this driver."


def _build_owned_vehicle_statement(owner_user_id: int):
  owned_vehicles = (
    select(Vehicle.vehicle_id)
    .where(Vehicle.owner_id == owner_user_id)
    .cte("owned_vehicles")
  )
  ranked_trips = (
    select(
      Trip.vehicle_id.label("vehicle_id"),
      Trip.route_id.label("route_id"),
      func.row_number()
      .over(
        partition_by=Trip.vehicle_id,
        order_by=(Trip.time_departed.desc(), Trip.trip_id.desc()),
      )
      .label("trip_rank"),
    )
    .join(owned_vehicles, owned_vehicles.c.vehicle_id == Trip.vehicle_id)
    .subquery("ranked_owned_vehicle_trips")
  )
  borrower = aliased(User, name="borrower")
  return (
    select(
      Vehicle.vehicle_id.label("vehicle_id"),
      Vehicle.plate_number.label("plate_number"),
      Vehicle.body_number.label("body_number"),
      Vehicle.vehicle_type.label("vehicle_type"),
      Vehicle.body_color.label("body_color"),
      Vehicle.condition.label("condition"),
      Vehicle.verification_status.label("verification_status"),
      Vehicle.is_listed_for_borrow.label("is_listed_for_borrow"),
      Vehicle.pickup_location.label("pickup_location"),
      VehicleBorrowerAssignment.vehicle_id.label("assignment_vehicle_id"),
      borrower.first_name.label("borrower_first_name"),
      borrower.last_name.label("borrower_last_name"),
      VehicleBorrowRequest.request_id.label("request_id"),
      VehicleBorrowRequest.decided_at.label("lent_since"),
      VehicleBorrowRequest.return_requested_at.label("return_requested_at"),
      Terminal.terminal_name.label("origin_name"),
      Destination.name.label("destination_name"),
    )
    .select_from(Vehicle)
    .outerjoin(
      VehicleBorrowerAssignment,
      VehicleBorrowerAssignment.vehicle_id == Vehicle.vehicle_id,
    )
    .outerjoin(borrower, borrower.user_id == VehicleBorrowerAssignment.borrower_id)
    .outerjoin(
      VehicleBorrowRequest,
      and_(
        VehicleBorrowRequest.request_id == VehicleBorrowerAssignment.request_id,
        VehicleBorrowRequest.status == "approved",
        VehicleBorrowRequest.vehicle_id == VehicleBorrowerAssignment.vehicle_id,
        VehicleBorrowRequest.borrower_id == VehicleBorrowerAssignment.borrower_id,
      ),
    )
    .outerjoin(
      ranked_trips,
      and_(
        ranked_trips.c.vehicle_id == Vehicle.vehicle_id,
        ranked_trips.c.trip_rank == 1,
      ),
    )
    .outerjoin(Route, ranked_trips.c.route_id == Route.route_id)
    .outerjoin(Terminal, Route.origin_id == Terminal.terminal_id)
    .outerjoin(Destination, Route.destination_id == Destination.destination_id)
    .where(Vehicle.owner_id == owner_user_id)
    .order_by(Vehicle.vehicle_id.asc())
  )


def get_my_owned_vehicle(
  db: Session,
  driver_account: Account,
) -> OwnedVehicleResponse:
  driver = get_driver_profile(db, driver_account)
  rows = db.execute(_build_owned_vehicle_statement(driver.user_id)).mappings().all()
  if not rows:
    return OwnedVehicleResponse(vehicle=None)
  if len(rows) > 1:
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail=OWNER_HAS_MULTIPLE_VEHICLES,
    )

  row = rows[0]
  last_trip_route = None
  if row["origin_name"] is not None and row["destination_name"] is not None:
    last_trip_route = VehicleBorrowRoute(
      origin_name=row["origin_name"],
      destination_name=row["destination_name"],
    )
  lent_out = None
  if row["assignment_vehicle_id"] is not None:
    lent_out = OwnedVehicleLentOut(
      request_id=row["request_id"],
      borrower_name=f'{row["borrower_first_name"]} {row["borrower_last_name"]}',
      lent_since=row["lent_since"],
      return_requested_at=row["return_requested_at"],
    )
  condition = getattr(row["condition"], "value", row["condition"])
  return OwnedVehicleResponse(
    vehicle=OwnedVehicleItem(
      vehicle_id=row["vehicle_id"],
      plate_number=row["plate_number"],
      body_number=row["body_number"],
      vehicle_type=row["vehicle_type"],
      body_color=row["body_color"],
      condition=condition,
      verification_status=row["verification_status"],
      is_listed_for_borrow=row["is_listed_for_borrow"],
      pickup_location=row["pickup_location"],
      last_trip_route=last_trip_route,
      lent_out=lent_out,
    )
  )


def _owned_vehicle_for_update(db: Session, owner_user_id: int) -> Vehicle:
  vehicle = (
    db.query(Vehicle)
    .filter(Vehicle.owner_id == owner_user_id)
    .populate_existing()
    .with_for_update()
    .first()
  )
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=VEHICLE_NOT_FOUND)
  return vehicle


def _has_assignment(db: Session, vehicle_id: int) -> bool:
  return (
    db.query(VehicleBorrowerAssignment)
    .filter(VehicleBorrowerAssignment.vehicle_id == vehicle_id)
    .first()
    is not None
  )


def _has_incomplete_trip(db: Session, vehicle_id: int) -> bool:
  return (
    db.query(Trip.trip_id)
    .filter(Trip.vehicle_id == vehicle_id, Trip.is_complete.is_(False))
    .first()
    is not None
  )


def _listing_audit(
  *, account_id: int, vehicle_id: int, details: str
) -> AuditLog:
  return AuditLog(
    actor_id=account_id,
    actor_type="account",
    action=AuditAction.UPDATE,
    target_table="vehicles",
    target_id=vehicle_id,
    details=details,
    context={"account_id": account_id, "vehicle_id": vehicle_id},
  )


def list_owned_vehicle(
  db: Session,
  driver_account: Account,
  *,
  pickup_location: str,
) -> VehicleListingResponse:
  try:
    pickup_location = VehicleListingRequest(
      pickup_location=pickup_location
    ).pickup_location
  except ValidationError as exc:
    raise RequestValidationError(
      [
        {
          "loc": ("body", *error["loc"]),
          "msg": error["msg"],
          "type": error["type"],
        }
        for error in exc.errors()
      ]
    ) from exc

  driver = get_driver_profile(db, driver_account)
  vehicle = _owned_vehicle_for_update(db, driver.user_id)

  if vehicle.verification_status != "verified":
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=VEHICLE_NOT_VERIFIED)
  if _has_assignment(db, vehicle.vehicle_id):
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=VEHICLE_IS_LENT_OUT)
  if _has_incomplete_trip(db, vehicle.vehicle_id):
    raise HTTPException(
      status_code=status.HTTP_409_CONFLICT,
      detail=VEHICLE_HAS_INCOMPLETE_TRIP,
    )

  try:
    vehicle.is_listed_for_borrow = True
    vehicle.pickup_location = pickup_location
    db.add(
      _listing_audit(
        account_id=driver_account.account_id,
        vehicle_id=vehicle.vehicle_id,
        details="Vehicle listed for borrowing",
      )
    )
    db.commit()
  except Exception:
    db.rollback()
    raise

  return VehicleListingResponse(
    vehicle_id=vehicle.vehicle_id,
    is_listed_for_borrow=vehicle.is_listed_for_borrow,
    pickup_location=vehicle.pickup_location,
    cancelled_request_count=0,
  )


def _build_cancel_pending_requests_statement(vehicle_id: int):
  return (
    update(VehicleBorrowRequest)
    .where(
      VehicleBorrowRequest.vehicle_id == vehicle_id,
      VehicleBorrowRequest.status == "pending",
    )
    .values(status="cancelled", decided_at=func.now())
    .returning(VehicleBorrowRequest.request_id, VehicleBorrowRequest.borrower_id)
  )


def unlist_owned_vehicle(
  db: Session,
  driver_account: Account,
  *,
  notification_events: list[BorrowingNotificationEvent] | None = None,
) -> VehicleListingResponse:
  driver = get_driver_profile(db, driver_account)
  vehicle = _owned_vehicle_for_update(db, driver.user_id)

  if _has_assignment(db, vehicle.vehicle_id):
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=VEHICLE_IS_LENT_OUT)

  if not vehicle.is_listed_for_borrow:
    return VehicleListingResponse(
      vehicle_id=vehicle.vehicle_id,
      is_listed_for_borrow=False,
      pickup_location=vehicle.pickup_location,
      cancelled_request_count=0,
    )

  try:
    vehicle.is_listed_for_borrow = False
    cancelled_request_rows = db.execute(
      _build_cancel_pending_requests_statement(vehicle.vehicle_id)
    ).mappings().all()
    cancelled_request_ids = [row["request_id"] for row in cancelled_request_rows]
    db.add(
      _listing_audit(
        account_id=driver_account.account_id,
        vehicle_id=vehicle.vehicle_id,
        details="Vehicle unlisted from borrowing",
      )
    )
    for request_id in cancelled_request_ids:
      db.add(
        AuditLog(
          actor_id=driver_account.account_id,
          actor_type="account",
          action=AuditAction.UPDATE,
          target_table="vehicle_borrow_requests",
          target_id=request_id,
          details="Borrow request cancelled",
          context={
            "account_id": driver_account.account_id,
            "vehicle_id": vehicle.vehicle_id,
            "request_id": request_id,
          },
        )
      )
    db.commit()
    if notification_events is not None:
      notification_events.extend(
        {
          "recipient_user_id": row["borrower_id"],
          "recipient_vehicle_id": None,
          "request_id": row["request_id"],
          "message": REQUEST_AUTO_CANCELLED_FOR_BORROWER,
        }
        for row in cancelled_request_rows
      )
  except Exception:
    db.rollback()
    raise

  return VehicleListingResponse(
    vehicle_id=vehicle.vehicle_id,
    is_listed_for_borrow=False,
    pickup_location=vehicle.pickup_location,
    cancelled_request_count=len(cancelled_request_ids),
  )


def _eligible_pool_vehicles_query(caller_user_id: int):
  has_assignment = exists(
    select(1)
    .select_from(VehicleBorrowerAssignment)
    .where(VehicleBorrowerAssignment.vehicle_id == Vehicle.vehicle_id)
  )
  return (
    select(Vehicle.vehicle_id)
    .select_from(Vehicle)
    .join(User, Vehicle.owner_id == User.user_id)
    .join(Account, User.account_id == Account.account_id)
    .where(
      Vehicle.is_listed_for_borrow.is_(True),
      Vehicle.verification_status == "verified",
      Account.status == AccountStatus.ACTIVE,
      Vehicle.owner_id != caller_user_id,
      ~has_assignment,
    )
  )


def _build_vehicle_pool_statements(caller_user_id: int):
  eligible_vehicles = _eligible_pool_vehicles_query(caller_user_id).cte(
    "eligible_pool_vehicles"
  )
  latest_trips = (
    select(
      Trip.vehicle_id.label("vehicle_id"),
      Trip.route_id.label("route_id"),
      func.row_number()
      .over(
        partition_by=Trip.vehicle_id,
        order_by=(Trip.time_departed.desc(), Trip.trip_id.desc()),
      )
      .label("trip_rank"),
    )
    .join(eligible_vehicles, eligible_vehicles.c.vehicle_id == Trip.vehicle_id)
    .subquery("ranked_vehicle_trips")
  )

  page_statement = (
    select(
      Vehicle.vehicle_id.label("vehicle_id"),
      Vehicle.plate_number.label("plate_number"),
      Vehicle.body_number.label("body_number"),
      Vehicle.body_color.label("body_color"),
      Vehicle.vehicle_type.label("vehicle_type"),
      Vehicle.condition.label("condition"),
      Vehicle.pickup_location.label("pickup_location"),
      User.first_name.label("owner_first_name"),
      User.last_name.label("owner_last_name"),
      Terminal.terminal_name.label("origin_name"),
      Destination.name.label("destination_name"),
    )
    .select_from(Vehicle)
    .join(eligible_vehicles, eligible_vehicles.c.vehicle_id == Vehicle.vehicle_id)
    .join(User, Vehicle.owner_id == User.user_id)
    .join(Account, User.account_id == Account.account_id)
    .outerjoin(
      latest_trips,
      and_(
        latest_trips.c.vehicle_id == Vehicle.vehicle_id,
        latest_trips.c.trip_rank == 1,
      ),
    )
    .outerjoin(Route, latest_trips.c.route_id == Route.route_id)
    .outerjoin(Terminal, Route.origin_id == Terminal.terminal_id)
    .outerjoin(Destination, Route.destination_id == Destination.destination_id)
    .order_by(Vehicle.vehicle_id.asc())
  )
  count_statement = select(func.count()).select_from(eligible_vehicles)
  return page_statement, count_statement


def list_vehicle_pool(
  db: Session,
  *,
  caller_user_id: int,
  page: int,
  limit: int,
) -> VehiclePoolResponse:
  page_statement, count_statement = _build_vehicle_pool_statements(caller_user_id)
  total = db.execute(count_statement).scalar_one()
  rows = db.execute(
    page_statement.offset((page - 1) * limit).limit(limit)
  ).mappings().all()
  items = []
  for row in rows:
    last_trip_route = None
    if row["origin_name"] is not None and row["destination_name"] is not None:
      last_trip_route = VehicleBorrowRoute(
        origin_name=row["origin_name"],
        destination_name=row["destination_name"],
      )
    condition = getattr(row["condition"], "value", row["condition"])
    items.append(
      VehiclePoolItem(
        vehicle_id=row["vehicle_id"],
        plate_number=row["plate_number"],
        body_number=row["body_number"],
        body_color=row["body_color"],
        vehicle_type=row["vehicle_type"],
        condition=condition,
        pickup_location=row["pickup_location"],
        owner_name=f"{row['owner_first_name']} {row['owner_last_name']}",
        last_trip_route=last_trip_route,
      )
    )
  return VehiclePoolResponse(items=items, total=total, page=page, limit=limit)
