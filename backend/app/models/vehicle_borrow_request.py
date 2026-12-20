from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.vehicle_statuses import (
  VEHICLE_BORROW_REQUEST_PENDING,
  VEHICLE_BORROW_REQUEST_STATUSES,
)

if TYPE_CHECKING:
  from app.models.user import User
  from app.models.vehicle import Vehicle, VehicleBorrowerAssignment


class VehicleBorrowRequest(Base):
  __tablename__ = "vehicle_borrow_requests"
  __table_args__ = (
    CheckConstraint(
      "status IN (" + ",".join(f"'{value}'" for value in VEHICLE_BORROW_REQUEST_STATUSES) + ")",
      name="ck_vehicle_borrow_requests_status",
    ),
    Index(
      "uq_vehicle_borrow_requests_pending_borrower",
      "borrower_id",
      unique=True,
      postgresql_where=text("status = 'pending'"),
    ),
    Index("ix_vehicle_borrow_requests_vehicle_status", "vehicle_id", "status"),
  )

  request_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  vehicle_id: Mapped[int] = mapped_column(
    ForeignKey(
      "vehicles.vehicle_id",
      name="fk_vehicle_borrow_requests_vehicle_id_vehicles",
      ondelete="CASCADE",
    ),
    nullable=False,
  )
  borrower_id: Mapped[int] = mapped_column(
    ForeignKey(
      "users.user_id",
      name="fk_vehicle_borrow_requests_borrower_id_users",
      ondelete="CASCADE",
    ),
    nullable=False,
  )
  status: Mapped[str] = mapped_column(
    String(20), nullable=False, server_default=VEHICLE_BORROW_REQUEST_PENDING
  )
  owner_message: Mapped[str | None] = mapped_column(String(255), nullable=True)
  return_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True), nullable=False, server_default=func.now()
  )
  decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
  return_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
  ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

  vehicle: Mapped["Vehicle"] = relationship(back_populates="borrow_requests")
  borrower: Mapped["User"] = relationship(back_populates="vehicle_borrow_requests")
  assignments: Mapped[list["VehicleBorrowerAssignment"]] = relationship(
    back_populates="borrow_request"
  )
