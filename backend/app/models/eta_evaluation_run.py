from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, JSON, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
  from app.models.eta_model_version import EtaModelVersion


class EtaEvaluationRun(Base):
  __tablename__ = "eta_evaluation_runs"
  __table_args__ = (
    CheckConstraint(
      "algorithm IN ('hgbr', 'random_forest', 'baseline', 'ridge')",
      name="ck_eta_evaluation_runs_algorithm",
    ),
    CheckConstraint(
      "evaluation_type IN ('backtest', 'live')",
      name="ck_eta_evaluation_runs_type",
    ),
    CheckConstraint(
      "horizon IN ('overall', '25', '50', '75')",
      name="ck_eta_evaluation_runs_horizon",
    ),
    CheckConstraint(
      "status IN ('completed', 'skipped')",
      name="ck_eta_evaluation_runs_status",
    ),
    CheckConstraint(
      "status <> 'completed' OR (mae_min IS NOT NULL AND median_ae_min IS NOT NULL AND rmse_min IS NOT NULL)",
      name="ck_eta_evaluation_runs_completed_has_metrics",
    ),
  )

  run_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
  created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
  algorithm: Mapped[str] = mapped_column(String(20), nullable=False)
  model_version_id: Mapped[int | None] = mapped_column(ForeignKey("eta_model_versions.version_id"), nullable=True)
  checkpoint_label: Mapped[str] = mapped_column(String(100), nullable=False)
  evaluation_type: Mapped[str] = mapped_column(String(16), nullable=False)
  status: Mapped[str] = mapped_column(String(12), nullable=False)
  n_legs: Mapped[int] = mapped_column(Integer, nullable=False)
  n_snapshots: Mapped[int] = mapped_column(Integer, nullable=False)
  mae_min: Mapped[float | None] = mapped_column(Numeric(10, 3), nullable=True)
  median_ae_min: Mapped[float | None] = mapped_column(Numeric(10, 3), nullable=True)
  rmse_min: Mapped[float | None] = mapped_column(Numeric(10, 3), nullable=True)
  horizon: Mapped[str] = mapped_column(String(16), nullable=False)
  excluded_rules: Mapped[dict] = mapped_column(JSON, nullable=False)
  notes: Mapped[str | None] = mapped_column(Text, nullable=True)

  model_version: Mapped["EtaModelVersion | None"] = relationship(back_populates="evaluation_runs")
