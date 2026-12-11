from datetime import datetime, timedelta, timezone
import importlib
import inspect
import pkgutil
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.permissions import _resolve_current_account, get_current_account, require_role
from app.database import Base
from app.enums import AccountRole, TripStatus
from app.models import __path__ as model_package_path
from app.models.eta_prediction import EtaPrediction
from app.models.trip import Trip
from app.routers.eta_study_admin import get_eta_study_summary
from app.services.leg_eligibility import EligibilityThresholds as BackendThresholds
from app.services.eta_study_admin import eta_study_summary


@pytest.fixture
def session():
  for module in pkgutil.iter_modules(model_package_path):
    importlib.import_module(f"app.models.{module.name}")
  engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
  )
  Base.metadata.create_all(engine)
  session_factory = sessionmaker(bind=engine)
  db = session_factory()
  try:
    yield db
  finally:
    db.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


def add_trip(session, trip_id, departed, arrived, *, completion_reason="driver", is_test=False):
  trip = Trip(
    trip_id=trip_id,
    driver_id=1,
    vehicle_id=1,
    route_id=1,
    status=TripStatus.OUTGOING,
    time_departed=departed,
    time_arrived=arrived,
    completion_reason=completion_reason,
    is_test=is_test,
    is_complete=True,
  )
  session.add(trip)
  session.flush()
  return trip


def test_backend_and_ai_ml_share_eligibility_threshold_objects():
  from ai_ml.src.leg_eligibility import EligibilityThresholds as AiMlThresholds
  from ai_ml.src.leg_eligibility import RULE_ORDER as AiMlRuleOrder
  from app.services.leg_eligibility import RULE_ORDER as BackendRuleOrder

  assert AiMlThresholds is BackendThresholds
  assert AiMlRuleOrder is BackendRuleOrder
  assert AiMlThresholds() == BackendThresholds()


def test_summary_requires_authentication(session):
  with pytest.raises(HTTPException) as error:
    _resolve_current_account(None, session)
  assert error.value.status_code == 401
  admin_dependency = inspect.signature(get_eta_study_summary).parameters["admin"].default.dependency
  assert admin_dependency.__defaults__[0].dependency is get_current_account


def test_summary_rejects_non_admin(session):
  with pytest.raises(HTTPException) as error:
    require_role(AccountRole.ADMIN)(SimpleNamespace(role=AccountRole.DRIVER))
  assert error.value.status_code == 403


def test_empty_summary_returns_empty_lists_and_zero_counts(session):
  data = eta_study_summary(session)
  assert data["legs"] == []
  assert data["versions"] == []
  assert data["evaluations"] == []
  assert data["counts"] == {
    "total_completed_legs": 0,
    "eligible_by_db_rules": 0,
    "test_flagged_legs": 0,
    "predictions_used": 0,
    "predictions_excluded_by_reason": {},
  }
  assert "GPS ping-count and matched-ping rules are not applied" in data["eligibility_basis"]
  assert "evaluate_eta_study.py is the authoritative" in data["eligibility_basis"]


def test_failed_predictions_are_excluded_and_leg_metrics_use_non_null_errors(session):
  departed = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
  arrived = departed + timedelta(minutes=20)
  add_trip(session, 1, departed, arrived)
  session.add_all([
    EtaPrediction(
      trip_id=1, predicted_at=departed + timedelta(minutes=2), predicted_eta_minutes=30,
      source="distance_speed_fallback", failure_reason=None, schema_version=1,
      error_seconds=120,
    ),
    EtaPrediction(
      trip_id=1, predicted_at=departed + timedelta(minutes=3), predicted_eta_minutes=25,
      source="distance_speed_fallback", failure_reason=None, schema_version=1,
      error_seconds=-60,
    ),
    EtaPrediction(
      trip_id=1, predicted_at=departed + timedelta(minutes=4), predicted_eta_minutes=20,
      source="distance_speed_fallback", failure_reason=None, schema_version=1,
      error_seconds=None,
    ),
    EtaPrediction(
      trip_id=1, predicted_at=departed + timedelta(minutes=5), predicted_eta_minutes=None,
      source="unavailable", failure_reason="off_route", schema_version=1,
    ),
  ])
  session.commit()

  data = eta_study_summary(session)
  leg = data["legs"][0]
  assert leg["successful_prediction_count"] == 3
  assert leg["successful_predictions_with_null_error_count"] == 1
  assert leg["leg_mae_minutes"] == pytest.approx(1.5)
  assert leg["mean_signed_error_minutes"] == pytest.approx(0.5)
  assert leg["first_successful_prediction_arrival_at"] == departed + timedelta(minutes=32)
  assert leg["first_successful_prediction_source"] == "distance_speed_fallback"
  assert data["counts"]["predictions_used"] == 3
  assert data["counts"]["predictions_excluded_by_reason"] == {"off_route": 1}
  assert data["versions"] == [{
    "version_id": None,
    "algorithm": "fallback",
    "n_training_trips": None,
    "data_cutoff": None,
    "is_active": None,
    "metrics": None,
    "prediction_count": 4,
    "successful_prediction_count": 3,
  }]


def test_summary_uses_db_eligibility_only_and_paginates_newest_first(session):
  start = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
  add_trip(session, 1, start, start + timedelta(minutes=10))
  add_trip(session, 2, start, start + timedelta(minutes=20), completion_reason="auto")
  add_trip(session, 3, start, start + timedelta(minutes=30), is_test=True)
  add_trip(session, 4, start, start + timedelta(minutes=2))
  add_trip(session, 5, start, start + timedelta(minutes=181))
  session.commit()

  data = eta_study_summary(session, limit=2)
  assert [item["trip_id"] for item in data["legs"]] == [5, 3]
  assert data["counts"]["total_completed_legs"] == 5
  assert data["counts"]["eligible_by_db_rules"] == 1
  assert data["counts"]["test_flagged_legs"] == 1
  assert {item["trip_id"]: item["rejection_reason"] for item in data["legs"]} == {
    5: "too_long",
    3: "test_flagged",
  }
  with pytest.raises(ValueError, match="between 1 and 200"):
    eta_study_summary(session, limit=0)
  with pytest.raises(ValueError, match="between 1 and 200"):
    eta_study_summary(session, limit=201)
  with pytest.raises(ValueError, match="non-negative"):
    eta_study_summary(session, offset=-1)
  parameters = inspect.signature(get_eta_study_summary).parameters
  limit_constraints = parameters["limit"].default.metadata
  offset_constraints = parameters["offset"].default.metadata
  assert any(getattr(item, "ge", None) == 1 for item in limit_constraints)
  assert any(getattr(item, "le", None) == 200 for item in limit_constraints)
  assert any(getattr(item, "ge", None) == 0 for item in offset_constraints)
