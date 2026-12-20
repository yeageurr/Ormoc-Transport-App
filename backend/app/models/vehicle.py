from datetime import datetime
from sqlalchemy import (
  String,
  Boolean,
  DateTime,
  Enum,
  ForeignKey,
  func,
  UniqueConstraint,
  CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from typing import TYPE_CHECKING

from app.database import Base
from app.enums import VehicleCondition, VehicleActivityStatus
from app.models.vehicle_statuses import (
  VEHICLE_VERIFICATION_PENDING,
  VEHICLE_VERIFICATION_STATUSES,
)

if TYPE_CHECKING:
  from app.models.user import User
  from app.models.geofence_event import GeofenceEvent
  from app.models.trip import Trip
  from app.models.vehicle_borrow_request import VehicleBorrowRequest



class VehicleBorrowerAssignment(Base):
  __tablename__ = "vehicle_borrower_assignments"
  __table_args__ = (
    UniqueConstraint("borrower_id", name="uq_vehicle_borrower_assignments_borrower_id"),
    UniqueConstraint("vehicle_id", name="uq_vehicle_borrower_assignments_vehicle_id"),
  )

  vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.vehicle_id", ondelete="CASCADE"), primary_key=True)
  borrower_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
  assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
  request_id: Mapped[int | None] = mapped_column(
    ForeignKey(
      "vehicle_borrow_requests.request_id",
      name="fk_vba_request_id_vbr",
      ondelete="SET NULL",
    ),
    nullable=True,
  )

  vehicle: Mapped["Vehicle"] = relationship(back_populates="borrower_assignments")
  borrower: Mapped["User"] = relationship(back_populates="borrower_assignments")
  borrow_request: Mapped["VehicleBorrowRequest | None"] = relationship(
    back_populates="assignments"
  )


class Vehicle(Base):
  __tablename__ = "vehicles"
  __table_args__ = (
    CheckConstraint(
      "verification_status IN (" + ",".join(f"'{value}'" for value in VEHICLE_VERIFICATION_STATUSES) + ")",
      name="ck_vehicles_verification_status",
    ),
    CheckConstraint(
      "NOT is_listed_for_borrow OR verification_status = 'verified'",
      name="ck_vehicles_listed_only_when_verified",
    ),
  )

  vehicle_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
  owner_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
  body_color: Mapped[str] = mapped_column(String(7), nullable=False)  # hex value, e.g. "#1D9E75"
  body_number: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
  plate_number: Mapped[str] = mapped_column(String(8), unique=True, nullable=False)
  vehicle_type: Mapped[str] = mapped_column(String(50), nullable=False)
  condition: Mapped[VehicleCondition] = mapped_column(
    Enum(VehicleCondition, name="vehicle_condition"), nullable=False, default=VehicleCondition.NEW
  )
  activity_status: Mapped[VehicleActivityStatus] = mapped_column(
    Enum(VehicleActivityStatus, name="vehicle_activity_status"),
    default=VehicleActivityStatus.ACTIVE,
  )
  is_registered: Mapped[bool] = mapped_column(Boolean, nullable=False)
  registry_expiration: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
  created_on: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
  updated_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), onupdate=func.now())
  verification_status: Mapped[str] = mapped_column(
    String(20), nullable=False, server_default=VEHICLE_VERIFICATION_PENDING
  )
  reviewed_by: Mapped[int | None] = mapped_column(
    ForeignKey("accounts.account_id", name="fk_vehicles_reviewed_by_accounts"), nullable=True
  )
  reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
  rejection_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
  registration_doc_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
  is_listed_for_borrow: Mapped[bool] = mapped_column(
    Boolean, nullable=False, server_default="false"
  )
  pickup_location: Mapped[str | None] = mapped_column(String(120), nullable=True)

  # Relationships
  borrower_assignments: Mapped[list[VehicleBorrowerAssignment]] = relationship(
    back_populates="vehicle", cascade="all, delete-orphan", order_by=VehicleBorrowerAssignment.assigned_at
  )
  owner: Mapped["User"] = relationship(foreign_keys=[owner_id], back_populates="vehicle")
  geofence_events: Mapped[list["GeofenceEvent"]] = relationship(back_populates="vehicle")
  direct_trips: Mapped[list["Trip"]] = relationship(back_populates="vehicle", foreign_keys="Trip.vehicle_id")
  borrow_requests: Mapped[list["VehicleBorrowRequest"]] = relationship(
    back_populates="vehicle", cascade="all, delete-orphan"
  )

  @property
  def borrowers(self) -> list["User"]:
    return [assignment.borrower for assignment in self.borrower_assignments]

  @property
  def borrower_ids(self) -> list[int]:
    return [assignment.borrower_id for assignment in self.borrower_assignments]

  @property
  def borrower_id(self) -> int | None:
    """Compatibility accessor for clients that still expect one borrower."""
    return self.borrower_ids[0] if self.borrower_ids else None
