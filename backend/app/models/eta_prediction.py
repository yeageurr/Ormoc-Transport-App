from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, JSON, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
  from app.models.trip import Trip
  from app.models.gps_log import GpsLog
  from app.models.eta_model_version import EtaModelVersion


class EtaPrediction(Base):
  __tablename__ = "eta_predictions"
  __table_args__ = (
    UniqueConstraint("trip_id", "gps_log_id", name="uq_eta_predictions_trip_gps_log"),
    Index("ix_eta_predictions_trip_id_predicted_at", "trip_id", "predicted_at"),
    Index("ix_eta_predictions_model_version_id", "model_version_id"),
    CheckConstraint(
      "source IN ('trained_model', 'distance_speed_fallback', 'unavailable')",
      name="ck_eta_predictions_source",
    ),
    CheckConstraint(
      "failure_reason IS NULL OR failure_reason IN ('stale_fix', 'no_fix', 'off_route', 'speed_zero', 'error')",
      name="ck_eta_predictions_failure_reason",
    ),
    CheckConstraint(
      "source NOT IN ('trained_model', 'distance_speed_fallback') OR predicted_eta_minutes IS NOT NULL",
      name="ck_eta_predictions_eta_required_for_available_source",
    ),
    CheckConstraint(
      "source <> 'unavailable' OR failure_reason IS NOT NULL",
      name="ck_eta_predictions_unavailable_has_failure_reason",
    ),
    CheckConstraint(
      "source <> 'trained_model' OR model_version_id IS NOT NULL",
      name="ck_eta_predictions_trained_model_has_version",
    ),
  )

  prediction_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  trip_id: Mapped[int] = mapped_column(ForeignKey("trips.trip_id"), nullable=False)
  gps_log_id: Mapped[int | None] = mapped_column(ForeignKey("gps_logs.gps_log_id"), nullable=True)
  predicted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
  predicted_eta_minutes: Mapped[float | None] = mapped_column(Numeric(7, 2), nullable=True)
  predicted_arrival_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
  source: Mapped[str] = mapped_column(String(32), nullable=False)
  failure_reason: Mapped[str | None] = mapped_column(String(24), nullable=True)
  model_version_id: Mapped[int | None] = mapped_column(ForeignKey("eta_model_versions.version_id"), nullable=True)
  schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
  features: Mapped[dict | None] = mapped_column(JSON, nullable=True)
  remaining_distance_km: Mapped[float | None] = mapped_column(Numeric(8, 3), nullable=True)
  baseline_eta_minutes: Mapped[float | None] = mapped_column(Numeric(7, 2), nullable=True)
  actual_arrival_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
  error_seconds: Mapped[float | None] = mapped_column(Numeric(12, 3), nullable=True)
  created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

  trip: Mapped["Trip"] = relationship(back_populates="eta_predictions")
  gps_log: Mapped["GpsLog | None"] = relationship(back_populates="eta_predictions")
  model_version: Mapped["EtaModelVersion | None"] = relationship(back_populates="predictions")
