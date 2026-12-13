from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DriverAvailabilityRequest(Base):
  __tablename__ = "driver_availability_requests"
  __table_args__ = (
    CheckConstraint(
      "status IN ('pending', 'confirmed', 'declined', 'expired')",
      name="ck_driver_availability_requests_status",
    ),
    Index(
      "uq_driver_availability_requests_pending_driver",
      "driver_id",
      unique=True,
      postgresql_where=text("status = 'pending'"),
    ),
    Index(
      "ix_driver_availability_requests_route_status_expires_at",
      "route_id",
      "status",
      "expires_at",
    ),
  )

  request_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  driver_id: Mapped[int] = mapped_column(ForeignKey("users.user_id"), nullable=False)
  route_id: Mapped[int] = mapped_column(ForeignKey("routes.route_id"), nullable=False)
  status: Mapped[str] = mapped_column(
    String(20),
    nullable=False,
    server_default=text("'pending'"),
  )
  requested_by: Mapped[int] = mapped_column(ForeignKey("accounts.account_id"), nullable=False)
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    nullable=False,
    server_default=func.now(),
  )
  responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
  expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
