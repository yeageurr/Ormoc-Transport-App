from datetime import datetime
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from typing import TYPE_CHECKING

from app.database import Base

if TYPE_CHECKING:
  from app.models.account import Account
  from app.models.vehicle import Vehicle
  from app.models.vehicle import VehicleBorrowerAssignment
  from app.models.trip import Trip
  from app.models.vehicle_borrow_request import VehicleBorrowRequest


class User(Base):
  __tablename__ = "users"
  __table_args__ = (
    CheckConstraint(
      "application_status IN ('pending','approved','rejected')",
      name="ck_users_application_status",
    ),
  )

  user_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
  # Public identifier shown to drivers.  This is deliberately separate from
  # the internal numeric user_id used by foreign keys throughout the system.
  driver_id: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
  account_id: Mapped[int] = mapped_column(
    ForeignKey("accounts.account_id"), unique=True, nullable=False
  )
  first_name: Mapped[str] = mapped_column(String(50), nullable=False)
  last_name: Mapped[str] = mapped_column(String(50), nullable=False)
  contact_number: Mapped[str] = mapped_column(String(11), unique=True, nullable=False)
  email: Mapped[str | None] = mapped_column(String(255), unique=True)
  license_num: Mapped[str] = mapped_column(String(13), unique=True, nullable=False)
  license_expiry: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
  application_status: Mapped[str] = mapped_column(String(20), nullable=False)
  reviewed_by: Mapped[int | None] = mapped_column(
    ForeignKey("accounts.account_id", name="fk_users_reviewed_by_accounts"),
    nullable=True,
  )
  reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
  rejection_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
  profile_photo_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
  license_photo_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
  selfie_photo_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
  submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
  last_followup_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

  # Relationships
  account: Mapped["Account"] = relationship(back_populates="user", foreign_keys=[account_id])
  vehicle: Mapped["Vehicle"] = relationship(
    back_populates="owner", foreign_keys="Vehicle.owner_id", uselist=False
  )
  borrower_assignments: Mapped[list["VehicleBorrowerAssignment"]] = relationship(
    back_populates="borrower", cascade="all"
  )
  vehicle_borrow_requests: Mapped[list["VehicleBorrowRequest"]] = relationship(
    back_populates="borrower", cascade="all, delete-orphan"
  )
  direct_trips: Mapped[list["Trip"]] = relationship(back_populates="driver", foreign_keys="Trip.driver_id")

  @property
  def active_vehicle(self):
    """Return this driver's borrowed assignment first, or an unborrowed owned vehicle."""
    if self.borrower_assignments:
      return self.borrower_assignments[0].vehicle
    if (
      self.vehicle is not None
      and self.vehicle.verification_status == "verified"
      and not self.vehicle.borrower_assignments
    ):
      return self.vehicle
    return None
