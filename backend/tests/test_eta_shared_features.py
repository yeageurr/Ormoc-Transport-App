from datetime import datetime, timedelta, timezone
import sys
from types import ModuleType, SimpleNamespace

import pandas as pd

from ai_ml.src.features import build_features
from app.enums import TripStatus
from app.services.eta_features import MODEL_FEATURE_COLUMNS, SCHEMA_VERSION, build_feature_dict
from app.services import eta_prediction
from app.models.eta_model_version import EtaModelVersion
from app.models.eta_prediction import EtaPrediction
from app.models.gps_log import GpsLog
from app.models.trip import Trip
from app.services import eta_service
from app.services.eta_service import build_eta_inputs, is_fresh_successful_prediction


def sample():
    return {
        "remaining_distance_km": 4.0,
        "route_distance_km": 10.0,
        "current_speed_kmh": 18.0,
        "route_average_speed_kmh": 12.0,
        "trip_elapsed_minutes": 20.0,
        "local_hour": 7,
        "day_of_week": 1,
        "is_returning": 0,
    }


def test_shared_features_match_previous_training_transform():
    row = sample()
    expected = {
        "remaining_distance_km": 4.0,
        "route_distance_km": 10.0,
        "remaining_route_fraction": 0.4,
        "current_speed_kmh": 18.0,
        "route_average_speed_kmh": 12.0,
        "trip_elapsed_minutes": 20.0,
        "local_hour_sin": 0.9659258262890683,
        "local_hour_cos": -0.25881904510252063,
        "day_of_week_sin": 0.7818314824680298,
        "day_of_week_cos": 0.6234898018587336,
        "is_returning": 0.0,
    }

    shared = build_feature_dict(row)
    trained = build_features(pd.DataFrame([row])).iloc[0].to_dict()

    assert tuple(shared) == MODEL_FEATURE_COLUMNS
    for name, value in expected.items():
        assert abs(shared[name] - value) < 1e-12
        assert abs(float(trained[name]) - value) < 1e-12


def test_live_features_use_ping_recorded_at_and_training_timezone():
    recorded_at = datetime(2026, 1, 5, 23, 30, tzinfo=timezone.utc)
    route = SimpleNamespace(
        distance=10.0,
        average_travel_duration=60.0,
        route_geometry={"type": "LineString", "coordinates": [[124.0, 11.0], [125.0, 11.0]]},
    )
    trip = SimpleNamespace(
        trip_id=42,
        route=route,
        time_departed=recorded_at - timedelta(hours=1),
        status=TripStatus.OUTGOING,
    )
    ping = SimpleNamespace(
        recorded_at=recorded_at,
        latitude=11.0,
        longitude=124.5,
        speed_kmh=18.0,
    )

    result = build_eta_inputs(trip, ping, now=recorded_at + timedelta(seconds=5))

    assert result.raw_sample["local_hour"] == 7
    assert result.raw_sample["day_of_week"] == 1  # Tuesday in Asia/Manila
    assert result.raw_sample["trip_elapsed_minutes"] == 60.0
    assert result.recorded_at == recorded_at


def test_off_route_prediction_is_unavailable_but_retains_projected_baseline():
    recorded_at = datetime.now(timezone.utc)
    route = SimpleNamespace(
        distance=10.0,
        average_travel_duration=60.0,
        route_geometry={"type": "LineString", "coordinates": [[124.0, 11.0], [125.0, 11.0]]},
    )
    trip = SimpleNamespace(
        trip_id=42,
        route=route,
        time_departed=recorded_at - timedelta(minutes=10),
        status=TripStatus.OUTGOING,
    )
    ping = SimpleNamespace(
        recorded_at=recorded_at,
        latitude=11.02,
        longitude=124.5,
        speed_kmh=18.0,
    )

    result = build_eta_inputs(trip, ping, now=recorded_at + timedelta(seconds=5))

    assert result.failure_reason == "off_route"
    assert result.estimate.source == "unavailable"
    assert result.remaining_distance_km is not None
    assert result.baseline_eta_minutes is not None


def test_only_latest_success_within_sixty_seconds_is_servable():
    now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    fresh = SimpleNamespace(
        source="distance_speed_fallback",
        predicted_eta_minutes=12.5,
        predicted_at=now - timedelta(seconds=59),
    )
    exactly_sixty_seconds_old = SimpleNamespace(
        source="trained_model",
        predicted_eta_minutes=12.5,
        predicted_at=now - timedelta(seconds=60),
    )
    failed = SimpleNamespace(
        source="unavailable",
        predicted_eta_minutes=None,
        predicted_at=now - timedelta(seconds=5),
    )

    assert is_fresh_successful_prediction(fresh, now)
    assert not is_fresh_successful_prediction(exactly_sixty_seconds_old, now)
    assert not is_fresh_successful_prediction(failed, now)


def test_model_load_is_cached_and_reloaded_for_a_different_version(tmp_path, monkeypatch):
    artifact = tmp_path / "checkpoint.joblib"
    artifact.write_bytes(b"fixture")
    calls = []

    class Estimator:
        def predict(self, frame):
            return [8.0]

    def fake_load(path):
        calls.append(path)
        return {
            "schema_version": SCHEMA_VERSION,
            "feature_columns": list(MODEL_FEATURE_COLUMNS),
            "estimator": Estimator(),
        }

    fake_joblib = ModuleType("joblib")
    fake_joblib.load = fake_load
    monkeypatch.setitem(sys.modules, "joblib", fake_joblib)
    monkeypatch.setitem(sys.modules, "sklearn", ModuleType("sklearn"))
    monkeypatch.setattr(eta_prediction, "_MODEL_CACHE_KEY", None)
    monkeypatch.setattr(eta_prediction, "_MODEL_CACHE", None)

    first = eta_prediction.predict_eta(sample(), artifact, model_version_id=1)
    repeated = eta_prediction.predict_eta(sample(), artifact, model_version_id=1)
    changed_version = eta_prediction.predict_eta(sample(), artifact, model_version_id=2)

    assert first.eta_minutes == repeated.eta_minutes == changed_version.eta_minutes == 8.0
    assert first.model_version_id == 1
    assert changed_version.model_version_id == 2
    assert len(calls) == 2


def test_unregistered_legacy_artifact_is_not_served(monkeypatch, tmp_path):
    artifact = tmp_path / "legacy.joblib"
    artifact.write_bytes(b"unregistered")
    calls = []

    fake_joblib = ModuleType("joblib")
    fake_joblib.load = lambda path: calls.append(path)
    monkeypatch.setitem(sys.modules, "joblib", fake_joblib)
    monkeypatch.setenv("ETA_MODEL_PATH", str(artifact))
    monkeypatch.setattr(eta_prediction, "_MODEL_CACHE_KEY", None)
    monkeypatch.setattr(eta_prediction, "_MODEL_CACHE", None)

    result = eta_prediction.predict_eta(sample())

    assert result.source == "distance_speed_fallback"
    assert result.eta_minutes is not None
    assert calls == []


def test_ping_background_task_uses_its_own_session_and_records_baseline(monkeypatch):
    recorded_at = datetime.now(timezone.utc)
    route = SimpleNamespace(
        distance=10.0,
        average_travel_duration=60.0,
        route_geometry={"type": "LineString", "coordinates": [[124.0, 11.0], [125.0, 11.0]]},
    )
    trip = SimpleNamespace(
        trip_id=42,
        route=route,
        time_departed=recorded_at - timedelta(minutes=10),
        status=TripStatus.OUTGOING,
    )
    ping = SimpleNamespace(
        gps_log_id=7,
        trip_id=42,
        recorded_at=recorded_at,
        latitude=11.0,
        longitude=124.5,
        speed_kmh=18.0,
    )

    class FakeQuery:
        def __init__(self, model, session):
            self.model = model
            self.session = session

        def filter(self, *args):
            return self

        def options(self, *args):
            return self

        def order_by(self, *args):
            return self

        def first(self):
            if self.model is EtaPrediction.prediction_id:
                return None
            if self.model is Trip:
                return trip
            if self.model is GpsLog:
                return ping
            if self.model is EtaModelVersion:
                return None
            raise AssertionError(f"Unexpected query model: {self.model}")

    class FakeSession:
        def __init__(self):
            self.rows = []
            self.closed = False

        def query(self, model):
            return FakeQuery(model, self)

        def add(self, row):
            self.rows.append(row)

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            self.closed = True

    session = FakeSession()
    monkeypatch.setattr(eta_service, "SessionLocal", lambda: session)

    eta_service.record_eta_prediction(trip.trip_id, ping.gps_log_id)

    assert session.closed
    assert len(session.rows) == 1
    row = session.rows[0]
    assert row.source == "distance_speed_fallback"
    assert row.predicted_at == recorded_at
    assert row.baseline_eta_minutes == 16.7
    assert row.predicted_eta_minutes == row.baseline_eta_minutes
    assert row.schema_version == 1
