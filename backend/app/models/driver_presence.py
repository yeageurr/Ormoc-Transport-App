from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DriverPresence(Base):
  __tablename__ = "driver_presence"

  driver_id: Mapped[int] = mapped_column(
    Integer,
    ForeignKey("users.user_id"),
    primary_key=True,
    autoincrement=False,
  )
  last_seen_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    nullable=False,
    server_default=func.now(),
  )
