from sqlalchemy.orm import Session, joinedload

from app.models.account import Account
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleBorrowerAssignment
from app.schemas.vehicle import DriverVehicleAvailabilityResponse


def _status_for_user(user: User) -> str:
  # Keep this branch tied to the same property used by the existing vehicle
  # endpoint and trip code. It is informational and does not authorize trips.
  if user.active_vehicle is not None:
    return "available"

  owned_vehicle = user.vehicle
  if owned_vehicle is None:
    return "no_vehicle"
  if owned_vehicle.verification_status == "pending":
    return "pending_verification"
  if owned_vehicle.verification_status == "rejected":
    return "rejected_verification"
  if owned_vehicle.borrower_assignments:
    return "lent_out"
  return "no_vehicle"


def get_driver_vehicle_availability(
  db: Session,
  driver_account: Account,
) -> DriverVehicleAvailabilityResponse:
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
    return DriverVehicleAvailabilityResponse(status="no_vehicle")
  return DriverVehicleAvailabilityResponse(status=_status_for_user(user))
