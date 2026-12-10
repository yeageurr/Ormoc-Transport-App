from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, JSON, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
  from app.models.eta_prediction import EtaPrediction
  from app.models.eta_evaluation_run import EtaEvaluationRun


class EtaModelVersion(Base):
  __tablename__ = "eta_model_versions"
  __table_args__ = (
    CheckConstraint("algorithm IN ('hgbr', 'random_forest')", name="ck_eta_model_versions_algorithm"),
  )

  version_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  algorithm: Mapped[str] = mapped_column(String(20), nullable=False)
  trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
  schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
  n_training_trips: Mapped[int] = mapped_column(Integer, nullable=False)
  n_training_snapshots: Mapped[int] = mapped_column(Integer, nullable=False)
  data_cutoff: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
  sklearn_version: Mapped[str] = mapped_column(String(32), nullable=False)
  artifact_path: Mapped[str] = mapped_column(String(500), nullable=False)
  metrics: Mapped[dict] = mapped_column(JSON, nullable=False)
  is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))

  predictions: Mapped[list["EtaPrediction"]] = relationship(back_populates="model_version")
  evaluation_runs: Mapped[list["EtaEvaluationRun"]] = relationship(back_populates="model_version")
