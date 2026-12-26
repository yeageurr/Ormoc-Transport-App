import logging
from typing import TypedDict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.enums import NotificationType
from app.models.user import User
from app.models.vehicle import Vehicle
from app.routers.notifications import send_targeted_notification

logger = logging.getLogger(__name__)


class BorrowingNotificationEvent(TypedDict):
  recipient_user_id: int | None
  recipient_vehicle_id: int | None
  request_id: int
  message: str


REQUEST_CREATED_FOR_OWNER = "A driver requested to borrow your vehicle."
REQUEST_CANCELLED_FOR_OWNER = "A borrow request for your vehicle was cancelled."
REQUEST_APPROVED_FOR_BORROWER = "Your vehicle borrow request was approved."
REQUEST_REJECTED_FOR_BORROWER = "Your vehicle borrow request was rejected."
REQUEST_AUTO_REJECTED_FOR_BORROWER = (
  "Your vehicle borrow request was declined because another request was approved."
)
REQUEST_AUTO_CANCELLED_FOR_BORROWER = (
  "Your vehicle borrow request was cancelled because the vehicle was unlisted."
)
RETURN_REQUESTED_FOR_OWNER = "The borrower requested to return your vehicle."
RETURN_CONFIRMED_FOR_BORROWER = "The owner confirmed the vehicle return."


async def dispatch_borrowing_notifications(events: list[BorrowingNotificationEvent]) -> None:
  """Deliver committed borrowing events with an independent background session."""
  if not events:
    return

  db: Session | None = None
  try:
    db = SessionLocal()
  except Exception as exc:
    logger.warning("Borrowing notification session failed (%s)", type(exc).__name__)
    return

  try:
    for event in events:
      try:
        recipient_user_id = event["recipient_user_id"]
        if recipient_user_id is None:
          owner_statement = select(Vehicle.owner_id).where(
            Vehicle.vehicle_id == event["recipient_vehicle_id"]
          )
          recipient_user_id = db.execute(owner_statement).scalar_one_or_none()
        if recipient_user_id is None:
          continue

        account_id = db.execute(
          select(User.account_id).where(User.user_id == recipient_user_id)
        ).scalar_one_or_none()
        if account_id is None:
          continue
        await send_targeted_notification(
          db,
          account_id,
          NotificationType.UPDATED,
          event["message"],
          reference_type="borrow_request",
          reference_id=event["request_id"],
        )
      except Exception as exc:
        db.rollback()
        logger.warning("Borrowing notification delivery failed (%s)", type(exc).__name__)
  finally:
    try:
      db.close()
    except Exception as exc:
      logger.warning("Borrowing notification session close failed (%s)", type(exc).__name__)
