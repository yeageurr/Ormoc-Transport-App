from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from typing import TYPE_CHECKING

from app.database import Base

if TYPE_CHECKING:
  from app.models.account import Account
  from app.models.vehicle import Vehicle
  from app.models.vehicle import VehicleBorrowerAssignment
  from app.models.trip import Trip


class User(Base):
  __tablename__ = "users"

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

  # Relationships
  account: Mapped["Account"] = relationship(back_populates="user")
  vehicle: Mapped["Vehicle"] = relationship(
    back_populates="owner", foreign_keys="Vehicle.owner_id", uselist=False
  )
  borrower_assignments: Mapped[list["VehicleBorrowerAssignment"]] = relationship(
    back_populates="borrower", cascade="all"
  )
  direct_trips: Mapped[list["Trip"]] = relationship(back_populates="driver", foreign_keys="Trip.driver_id")

  @property
  def active_vehicle(self):
    """Return this driver's borrowed assignment first, or an unborrowed owned vehicle."""
    if self.borrower_assignments:
      return self.borrower_assignments[0].vehicle
    if self.vehicle is not None and not self.vehicle.borrower_assignments:
      return self.vehicle
    return None
