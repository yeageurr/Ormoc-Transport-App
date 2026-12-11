from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class EtaStudyLegRow(BaseModel):
  trip_id: int
  route_id: int
  direction: str
  start_time: datetime
  actual_arrival_at: datetime
  actual_duration_minutes: float
  successful_prediction_count: int
  successful_predictions_with_null_error_count: int
  first_successful_prediction_arrival_at: datetime | None
  first_successful_prediction_source: str | None
  first_successful_prediction_model_version_id: int | None
  leg_mae_minutes: float | None = Field(
    description="Mean absolute prediction error for this leg, in minutes; null when no successful prediction has an actual error."
  )
  mean_signed_error_minutes: float | None = Field(
    default=None,
    description="Signed error is actual minus predicted; values are expressed in minutes.",
  )
  is_test: bool
  eligible_by_db_rules: bool
  rejection_reason: str | None


class EtaStudyVersionRow(BaseModel):
  version_id: int | None
  algorithm: str
  n_training_trips: int | None
  data_cutoff: datetime | None
  is_active: bool | None
  metrics: dict[str, Any] | None
  prediction_count: int = Field(description="All stored prediction rows assigned to this model version.")
  successful_prediction_count: int = Field(
    description="Rows with failure_reason null and source other than unavailable."
  )


class EtaStudyEvaluationRow(BaseModel):
  run_id: int
  created_at: datetime
  algorithm: str
  model_version_id: int | None
  checkpoint_label: str
  evaluation_type: str
  status: str
  n_legs: int
  n_snapshots: int
  mae_min: float | None
  median_ae_min: float | None
  rmse_min: float | None
  horizon: str
  excluded_rules: dict[str, Any]
  notes: str | None


class EtaStudyCounts(BaseModel):
  total_completed_legs: int
  eligible_by_db_rules: int
  test_flagged_legs: int
  predictions_used: int = Field(description="Successful prediction rows belonging to completed legs.")
  predictions_excluded_by_reason: dict[str, int] = Field(
    description="Failed prediction rows belonging to completed legs, grouped by failure reason."
  )


class EtaStudySummaryResponse(BaseModel):
  eligibility_basis: str = Field(
    description=(
      "Eligibility uses database-retained completion, completion reason, test flag, "
      "and duration only. GPS ping-count and matched-ping rules are not applied here "
      "because biweekly cleanup archives GPS logs; evaluate_eta_study.py is the "
      "authoritative eligibility result."
    )
  )
  legs: list[EtaStudyLegRow]
  versions: list[EtaStudyVersionRow]
  evaluations: list[EtaStudyEvaluationRow]
  counts: EtaStudyCounts
