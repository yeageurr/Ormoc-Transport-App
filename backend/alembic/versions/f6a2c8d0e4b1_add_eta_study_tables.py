"""Add ETA model registry, prediction log, and evaluation runs.

Revision ID: f6a2c8d0e4b1
Revises: f5a1c9d2e7b4
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa


revision = "f6a2c8d0e4b1"
down_revision = "f5a1c9d2e7b4"
branch_labels = None
depends_on = None


def upgrade() -> None:
  op.create_table(
    "eta_model_versions",
    sa.Column("version_id", sa.Integer(), autoincrement=True, nullable=False),
    sa.Column("algorithm", sa.String(length=20), nullable=False),
    sa.Column("trained_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("schema_version", sa.Integer(), nullable=False),
    sa.Column("n_training_trips", sa.Integer(), nullable=False),
    sa.Column("n_training_snapshots", sa.Integer(), nullable=False),
    sa.Column("data_cutoff", sa.DateTime(timezone=True), nullable=False),
    sa.Column("sklearn_version", sa.String(length=32), nullable=False),
    sa.Column("artifact_path", sa.String(length=500), nullable=False),
    sa.Column("metrics", sa.JSON(), nullable=False),
    sa.Column("is_active", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    sa.CheckConstraint(
      "algorithm IN ('hgbr', 'random_forest')",
      name="ck_eta_model_versions_algorithm",
    ),
    sa.PrimaryKeyConstraint("version_id"),
  )
  op.create_table(
    "eta_predictions",
    sa.Column("prediction_id", sa.Integer(), autoincrement=True, nullable=False),
    sa.Column("trip_id", sa.Integer(), nullable=False),
    sa.Column("gps_log_id", sa.Integer(), nullable=True),
    sa.Column("predicted_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("predicted_eta_minutes", sa.Numeric(precision=7, scale=2), nullable=True),
    sa.Column("predicted_arrival_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("source", sa.String(length=32), nullable=False),
    sa.Column("failure_reason", sa.String(length=24), nullable=True),
    sa.Column("model_version_id", sa.Integer(), nullable=True),
    sa.Column("schema_version", sa.Integer(), nullable=False),
    sa.Column("features", sa.JSON(), nullable=True),
    sa.Column("remaining_distance_km", sa.Numeric(precision=8, scale=3), nullable=True),
    sa.Column("baseline_eta_minutes", sa.Numeric(precision=7, scale=2), nullable=True),
    sa.Column("actual_arrival_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("error_seconds", sa.Numeric(precision=12, scale=3), nullable=True),
    sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    sa.CheckConstraint(
      "source IN ('trained_model', 'distance_speed_fallback', 'unavailable')",
      name="ck_eta_predictions_source",
    ),
    sa.CheckConstraint(
      "failure_reason IS NULL OR failure_reason IN ('stale_fix', 'no_fix', 'off_route', 'speed_zero', 'error')",
      name="ck_eta_predictions_failure_reason",
    ),
    sa.CheckConstraint(
      "source NOT IN ('trained_model', 'distance_speed_fallback') OR predicted_eta_minutes IS NOT NULL",
      name="ck_eta_predictions_eta_required_for_available_source",
    ),
    sa.CheckConstraint(
      "source <> 'unavailable' OR failure_reason IS NOT NULL",
      name="ck_eta_predictions_unavailable_has_failure_reason",
    ),
    sa.CheckConstraint(
      "source <> 'trained_model' OR model_version_id IS NOT NULL",
      name="ck_eta_predictions_trained_model_has_version",
    ),
    sa.ForeignKeyConstraint(["trip_id"], ["trips.trip_id"]),
    sa.ForeignKeyConstraint(["gps_log_id"], ["gps_logs.gps_log_id"]),
    sa.ForeignKeyConstraint(["model_version_id"], ["eta_model_versions.version_id"]),
    sa.PrimaryKeyConstraint("prediction_id"),
    sa.UniqueConstraint("trip_id", "gps_log_id", name="uq_eta_predictions_trip_gps_log"),
  )
  op.create_index(
    "ix_eta_predictions_trip_id_predicted_at",
    "eta_predictions",
    ["trip_id", "predicted_at"],
    unique=False,
  )
  op.create_index(
    "ix_eta_predictions_model_version_id",
    "eta_predictions",
    ["model_version_id"],
    unique=False,
  )
  op.create_table(
    "eta_evaluation_runs",
    sa.Column("run_id", sa.Integer(), autoincrement=True, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    sa.Column("algorithm", sa.String(length=20), nullable=False),
    sa.Column("model_version_id", sa.Integer(), nullable=True),
    sa.Column("checkpoint_label", sa.String(length=100), nullable=False),
    sa.Column("evaluation_type", sa.String(length=16), nullable=False),
    sa.Column("status", sa.String(length=12), nullable=False),
    sa.Column("n_legs", sa.Integer(), nullable=False),
    sa.Column("n_snapshots", sa.Integer(), nullable=False),
    sa.Column("mae_min", sa.Numeric(precision=10, scale=3), nullable=True),
    sa.Column("median_ae_min", sa.Numeric(precision=10, scale=3), nullable=True),
    sa.Column("rmse_min", sa.Numeric(precision=10, scale=3), nullable=True),
    sa.Column("horizon", sa.String(length=16), nullable=False),
    sa.Column("excluded_rules", sa.JSON(), nullable=False),
    sa.Column("notes", sa.Text(), nullable=True),
    sa.CheckConstraint(
      "algorithm IN ('hgbr', 'random_forest', 'baseline', 'ridge')",
      name="ck_eta_evaluation_runs_algorithm",
    ),
    sa.CheckConstraint(
      "evaluation_type IN ('backtest', 'live')",
      name="ck_eta_evaluation_runs_type",
    ),
    sa.CheckConstraint(
      "horizon IN ('overall', '25', '50', '75')",
      name="ck_eta_evaluation_runs_horizon",
    ),
    sa.CheckConstraint(
      "status IN ('completed', 'skipped')",
      name="ck_eta_evaluation_runs_status",
    ),
    sa.CheckConstraint(
      "status <> 'completed' OR (mae_min IS NOT NULL AND median_ae_min IS NOT NULL AND rmse_min IS NOT NULL)",
      name="ck_eta_evaluation_runs_completed_has_metrics",
    ),
    sa.ForeignKeyConstraint(["model_version_id"], ["eta_model_versions.version_id"]),
    sa.PrimaryKeyConstraint("run_id"),
  )
  op.create_index(
    "ix_gps_logs_trip_id_recorded_at",
    "gps_logs",
    ["trip_id", "recorded_at"],
    unique=False,
  )


def downgrade() -> None:
  op.drop_index("ix_gps_logs_trip_id_recorded_at", table_name="gps_logs")
  op.drop_table("eta_evaluation_runs")
  op.drop_index("ix_eta_predictions_model_version_id", table_name="eta_predictions")
  op.drop_index("ix_eta_predictions_trip_id_predicted_at", table_name="eta_predictions")
  op.drop_table("eta_predictions")
  op.drop_table("eta_model_versions")
