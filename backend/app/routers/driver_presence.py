from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.permissions import get_driver_profile, require_role
from app.database import get_db
from app.enums import AccountRole
from app.models.account import Account
from app.models.driver_availability_request import DriverAvailabilityRequest
from app.models.driver_presence import DriverPresence
from app.schemas.driver_presence import DriverHeartbeatResponse


router = APIRouter()


def _build_presence_upsert(driver_id: int):
  return (
    insert(DriverPresence)
    .values(driver_id=driver_id, last_seen_at=func.now())
    .on_conflict_do_update(
      index_elements=[DriverPresence.driver_id],
      set_={"last_seen_at": func.now()},
    )
  )


@router.post("/heartbeat", response_model=DriverHeartbeatResponse)
def driver_heartbeat(
  db: Session = Depends(get_db),
  current_driver: Account = Depends(require_role(AccountRole.DRIVER)),
) -> DriverHeartbeatResponse:
  driver = get_driver_profile(db, current_driver)
  db.execute(_build_presence_upsert(driver.user_id))
  pending_request = (
    db.query(DriverAvailabilityRequest)
    .filter(
      DriverAvailabilityRequest.driver_id == driver.user_id,
      DriverAvailabilityRequest.status == "pending",
      DriverAvailabilityRequest.expires_at > func.now(),
    )
    .first()
  )
  db.commit()
  return DriverHeartbeatResponse(
    active=True,
    pending_request=(
      {
        "request_id": pending_request.request_id,
        "route_id": pending_request.route_id,
        "expires_at": pending_request.expires_at,
      }
      if pending_request is not None
      else None
    ),
  )
