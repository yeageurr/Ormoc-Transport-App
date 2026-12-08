from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, Enum, ForeignKey, func, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from typing import TYPE_CHECKING

from app.database import Base
from app.enums import VehicleCondition, VehicleActivityStatus

if TYPE_CHECKING:
  from app.models.user import User
  from app.models.geofence_event import GeofenceEvent
  from app.models.trip import Trip



class VehicleBorrowerAssignment(Base):
  __tablename__ = "vehicle_borrower_assignments"
  __table_args__ = (UniqueConstraint("borrower_id", name="uq_vehicle_borrower_assignments_borrower_id"),)

  vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.vehicle_id", ondelete="CASCADE"), primary_key=True)
  borrower_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
  assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

  vehicle: Mapped["Vehicle"] = relationship(back_populates="borrower_assignments")
  borrower: Mapped["User"] = relationship(back_populates="borrower_assignments")


class Vehicle(Base):
  __tablename__ = "vehicles"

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

  # Relationships
  borrower_assignments: Mapped[list[VehicleBorrowerAssignment]] = relationship(
    back_populates="vehicle", cascade="all, delete-orphan", order_by=VehicleBorrowerAssignment.assigned_at
  )
  owner: Mapped["User"] = relationship(foreign_keys=[owner_id], back_populates="vehicle")
  geofence_events: Mapped[list["GeofenceEvent"]] = relationship(back_populates="vehicle")
  direct_trips: Mapped[list["Trip"]] = relationship(back_populates="vehicle", foreign_keys="Trip.vehicle_id")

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
