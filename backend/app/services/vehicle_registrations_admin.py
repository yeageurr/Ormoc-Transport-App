from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, update
from sqlalchemy.orm import Session, joinedload

from app.enums import AuditAction
from app.models.audit_log import AuditLog
from app.models.vehicle import Vehicle
from app.schemas.vehicle_registration_admin import (
  VehicleRegistrationDetail,
  VehicleRegistrationItem,
  VehicleRegistrationListResponse,
  VehicleRegistrationOwnerDetail,
  VehicleRegistrationOwnerSummary,
  VehicleRegistrationReviewResponse,
  VehicleVerificationStatus,
)
from app.services.vehicle_registration_notifications import (
  VehicleRegistrationNotificationEvent,
  build_vehicle_registration_notification_event,
)


VEHICLE_REGISTRATION_NOT_FOUND = "Vehicle registration not found."
VEHICLE_REGISTRATION_NOT_PENDING = "Only pending vehicle registrations can be reviewed."


def _build_vehicle_registrations_query(db: Session, status_filter: VehicleVerificationStatus):
  return (
    db.query(Vehicle)
    .options(joinedload(Vehicle.owner))
    .filter(Vehicle.verification_status == status_filter)
  )


def _vehicle_item(vehicle: Vehicle) -> VehicleRegistrationItem:
  owner = vehicle.owner
  return VehicleRegistrationItem(
    vehicle_id=vehicle.vehicle_id,
    plate_number=vehicle.plate_number,
    body_number=vehicle.body_number,
    body_color=vehicle.body_color,
    vehicle_type=vehicle.vehicle_type,
    registry_expiration=vehicle.registry_expiration,
    verification_status=vehicle.verification_status,
    rejection_reason=vehicle.rejection_reason,
    created_on=vehicle.created_on,
    reviewed_at=vehicle.reviewed_at,
    has_document=vehicle.registration_doc_path is not None,
    owner=VehicleRegistrationOwnerSummary.model_validate(owner),
  )


def _vehicle_detail(vehicle: Vehicle) -> VehicleRegistrationDetail:
  item = _vehicle_item(vehicle)
  owner = VehicleRegistrationOwnerDetail.model_validate(vehicle.owner)
  return VehicleRegistrationDetail(**item.model_dump(exclude={"owner"}), owner=owner)


def list_vehicle_registrations(
  db: Session,
  *,
  status_filter: VehicleVerificationStatus,
  page: int,
  limit: int,
) -> VehicleRegistrationListResponse:
  query = _build_vehicle_registrations_query(db, status_filter)
  total = query.count()
  vehicles = (
    query.order_by(Vehicle.created_on.asc(), Vehicle.vehicle_id.asc())
    .offset((page - 1) * limit)
    .limit(limit)
    .all()
  )
  return VehicleRegistrationListResponse(
    items=[_vehicle_item(vehicle) for vehicle in vehicles],
    total=total,
    page=page,
    limit=limit,
  )


def get_vehicle_registration(db: Session, vehicle_id: int) -> VehicleRegistrationDetail:
  vehicle = (
    db.query(Vehicle)
    .options(joinedload(Vehicle.owner))
    .filter(Vehicle.vehicle_id == vehicle_id)
    .first()
  )
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=VEHICLE_REGISTRATION_NOT_FOUND)
  return _vehicle_detail(vehicle)


def build_vehicle_review_claim_statement(
  vehicle_id: int,
  admin_account_id: int,
  decision: Literal["verified", "rejected"],
  reason: str | None,
):
  return (
    update(Vehicle)
    .where(Vehicle.vehicle_id == vehicle_id, Vehicle.verification_status == "pending")
    .values(
      verification_status=decision,
      is_registered=decision == "verified",
      reviewed_by=admin_account_id,
      reviewed_at=func.now(),
      rejection_reason=reason,
    )
    .returning(Vehicle.vehicle_id)
  )


def _review_vehicle_registration(
  db: Session,
  *,
  vehicle_id: int,
  admin_account_id: int,
  decision: Literal["verified", "rejected"],
  reason: str | None,
  notification_events: list[VehicleRegistrationNotificationEvent] | None = None,
) -> VehicleRegistrationReviewResponse:
  vehicle = db.query(Vehicle).filter(Vehicle.vehicle_id == vehicle_id).first()
  if vehicle is None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=VEHICLE_REGISTRATION_NOT_FOUND)
  owner_user_id = vehicle.owner_id
  try:
    claimed_vehicle_id = db.execute(
      build_vehicle_review_claim_statement(vehicle_id, admin_account_id, decision, reason)
    ).scalar_one_or_none()
    if claimed_vehicle_id is None:
      db.rollback()
      if db.query(Vehicle).filter(Vehicle.vehicle_id == vehicle_id).first() is None:
        raise HTTPException(
          status_code=status.HTTP_404_NOT_FOUND,
          detail=VEHICLE_REGISTRATION_NOT_FOUND,
        )
      raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=VEHICLE_REGISTRATION_NOT_PENDING,
      )

    db.add(
      AuditLog(
        actor_id=admin_account_id,
        actor_type="account",
        action=AuditAction.UPDATE,
        target_table="vehicles",
        target_id=vehicle_id,
        details=(
          "Vehicle registration approved"
          if decision == "verified"
          else "Vehicle registration rejected"
        ),
        context={"admin_account_id": admin_account_id, "vehicle_id": vehicle_id},
      )
    )
    db.commit()
  except HTTPException:
    raise
  except Exception:
    db.rollback()
    raise

  if notification_events is not None:
    notification_events.append(
      build_vehicle_registration_notification_event(owner_user_id, vehicle_id, decision)
    )

  return VehicleRegistrationReviewResponse(vehicle_id=vehicle_id, verification_status=decision)


def approve_vehicle_registration(
  db: Session,
  *,
  vehicle_id: int,
  admin_account_id: int,
  notification_events: list[VehicleRegistrationNotificationEvent] | None = None,
) -> VehicleRegistrationReviewResponse:
  return _review_vehicle_registration(
    db,
    vehicle_id=vehicle_id,
    admin_account_id=admin_account_id,
    decision="verified",
    reason=None,
    notification_events=notification_events,
  )


def reject_vehicle_registration(
  db: Session,
  *,
  vehicle_id: int,
  admin_account_id: int,
  reason: str,
  notification_events: list[VehicleRegistrationNotificationEvent] | None = None,
) -> VehicleRegistrationReviewResponse:
  return _review_vehicle_registration(
    db,
    vehicle_id=vehicle_id,
    admin_account_id=admin_account_id,
    decision="rejected",
    reason=reason,
    notification_events=notification_events,
  )
