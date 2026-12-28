import logging
from typing import TypedDict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.enums import NotificationType
from app.models.user import User
from app.routers.notifications import send_targeted_notification

logger = logging.getLogger(__name__)

VEHICLE_REGISTRATION_APPROVED_MESSAGE = "Your vehicle registration was approved."
VEHICLE_REGISTRATION_REJECTED_MESSAGE = (
  "Your vehicle registration was rejected. Check My Vehicle for details."
)


class VehicleRegistrationNotificationEvent(TypedDict):
  owner_user_id: int | None
  vehicle_id: int
  verification_status: str


def build_vehicle_registration_notification_event(
  owner_user_id: int | None,
  vehicle_id: int,
  verification_status: str,
) -> VehicleRegistrationNotificationEvent:
  return {
    "owner_user_id": owner_user_id,
    "vehicle_id": vehicle_id,
    "verification_status": verification_status,
  }


async def dispatch_vehicle_registration_notification(
  event: VehicleRegistrationNotificationEvent,
) -> None:
  """Send one committed vehicle decision using a separate best-effort session."""
  owner_user_id = event["owner_user_id"]
  if owner_user_id is None:
    return

  db: Session | None = None
  try:
    db = SessionLocal()
  except Exception as exc:
    logger.warning("Vehicle registration notification session failed (%s)", type(exc).__name__)
    return

  try:
    try:
      recipient_account_id = db.execute(
        select(User.account_id).where(User.user_id == owner_user_id)
      ).scalar_one_or_none()
      if recipient_account_id is None:
        return

      message = (
        VEHICLE_REGISTRATION_APPROVED_MESSAGE
        if event["verification_status"] == "verified"
        else VEHICLE_REGISTRATION_REJECTED_MESSAGE
      )
      await send_targeted_notification(
        db,
        recipient_account_id,
        NotificationType.UPDATED,
        message,
        reference_type="vehicle_registration",
        reference_id=event["vehicle_id"],
      )
    except Exception as exc:
      try:
        db.rollback()
      except Exception:
        pass
      logger.warning("Vehicle registration notification delivery failed (%s)", type(exc).__name__)
  finally:
    try:
      db.close()
    except Exception as exc:
      logger.warning("Vehicle registration notification session close failed (%s)", type(exc).__name__)
