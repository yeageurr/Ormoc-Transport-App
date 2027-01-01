"""ETA inference with a cached active estimator and distance/speed fallback."""

from __future__ import annotations

import logging
import os
import importlib
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

from app.services.eta_features import (
  MODEL_FEATURE_COLUMNS as FEATURE_COLUMNS,
  SCHEMA_VERSION,
  build_feature_dict,
)

logger = logging.getLogger(__name__)
MAX_ETA_MINUTES = 240.0
DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[3] / "ai_ml" / "models" / "eta_model.joblib"
_MODEL_CACHE_KEY: tuple[int | None, str] | None = None
_MODEL_CACHE: tuple[Any, Any] | None = None
_MODEL_FAILURE_LOGGED: set[int | None] = set()


@dataclass(frozen=True)
class EtaEstimate:
  eta_minutes: float | None
  source: str
  model_version_id: int | None = None

  def as_dict(self) -> dict[str, Any]:
    return asdict(self)


def _baseline_eta(features: dict[str, float]) -> float | None:
  remaining = features["remaining_distance_km"]
  if remaining <= 0:
    return 0.0
  current_speed = features["current_speed_kmh"]
  route_speed = features["route_average_speed_kmh"]
  usable_speed = current_speed if current_speed >= 5.0 else route_speed
  if usable_speed <= 0:
    return None
  return round(min(remaining / usable_speed * 60, MAX_ETA_MINUTES), 1)


def baseline_eta_minutes(sample: dict[str, Any]) -> float | None:
  """Return the same distance/speed baseline used when the model is absent."""
  features = build_feature_dict(sample)
  return _baseline_eta(features)


def _log_model_failure_once(model_version_id: int | None, message: str, *args: Any) -> None:
  if model_version_id in _MODEL_FAILURE_LOGGED:
    return
  _MODEL_FAILURE_LOGGED.add(model_version_id)
  logger.warning(message, *args)


def _load_estimator(
  model_path: Path,
  model_version_id: int | None,
) -> tuple[Any, Any] | None:
  global _MODEL_CACHE_KEY, _MODEL_CACHE
  try:
    resolved_path = model_path.resolve()
  except Exception as error:
    cache_key = (model_version_id, str(model_path))
    if _MODEL_CACHE_KEY == cache_key:
      return _MODEL_CACHE
    _MODEL_CACHE_KEY = cache_key
    _MODEL_CACHE = None
    _log_model_failure_once(
      model_version_id,
      "Could not load ETA model version %s (%s); using distance/speed fallback",
      model_version_id,
      type(error).__name__,
    )
    return None

  cache_key = (model_version_id, str(resolved_path))
  if _MODEL_CACHE_KEY == cache_key:
    return _MODEL_CACHE
  _MODEL_CACHE_KEY = cache_key
  _MODEL_CACHE = None
  try:
    if not resolved_path.is_file():
      _log_model_failure_once(
        model_version_id,
        "ETA model version %s is missing file %s; using distance/speed fallback",
        model_version_id,
        model_path.name,
      )
      return None

    import_started = perf_counter()
    import sklearn  # noqa: F401 - a model artifact requires scikit-learn to deserialize
    joblib = importlib.import_module("joblib")
    pd = importlib.import_module("pandas")
    dependency_import_seconds = perf_counter() - import_started

    load_started = perf_counter()
    bundle = joblib.load(resolved_path)
    artifact_load_seconds = perf_counter() - load_started
    if bundle.get("schema_version") != SCHEMA_VERSION:
      raise ValueError("ETA model feature schema does not match this application")
    if bundle.get("feature_columns") != list(FEATURE_COLUMNS):
      raise ValueError("ETA model feature order does not match this application")
    _MODEL_CACHE = (bundle["estimator"], pd)
    logger.info(
      "ETA model version %s loaded: dependency_import_seconds=%.3f artifact_load_seconds=%.3f",
      model_version_id,
      dependency_import_seconds,
      artifact_load_seconds,
    )
    return _MODEL_CACHE
  except Exception as error:
    _log_model_failure_once(
      model_version_id,
      "Could not load ETA model version %s (%s); using distance/speed fallback",
      model_version_id,
      type(error).__name__,
    )
    return None


def load_registered_model(model_path: Path, model_version_id: int) -> bool:
  """Warm the versioned model cache and report whether inference can use it."""
  return _load_estimator(model_path, model_version_id) is not None


def predict_eta(
  sample: dict[str, Any],
  model_path: Path | None = None,
  model_version_id: int | None = None,
) -> EtaEstimate:
  """Predict remaining minutes, falling back when no usable model is available.

  The caller supplies only the currently active model version, if one exists.
  The cache key changes when that version or artifact path changes.
  """
  features = build_feature_dict(sample)
  fallback = _baseline_eta(features)
  if fallback is not None:
    fallback_estimate = EtaEstimate(fallback, "distance_speed_fallback")
  else:
    fallback_estimate = None

  explicitly_requested_path = model_path is not None
  # API inference only uses a registered active version. The offline CLI may
  # still explicitly point at a local artifact without logging a DB prediction.
  if model_version_id is None and not explicitly_requested_path:
    return fallback_estimate or EtaEstimate(None, "unavailable")

  path = model_path or Path(os.getenv("ETA_MODEL_PATH", str(DEFAULT_MODEL_PATH)))
  cached = _load_estimator(path, model_version_id)
  if cached is None:
    return fallback_estimate or EtaEstimate(None, "unavailable")

  estimator, pd = cached
  try:
    frame = pd.DataFrame([[features[column] for column in FEATURE_COLUMNS]], columns=FEATURE_COLUMNS)
    raw_prediction = float(estimator.predict(frame)[0])
    if not math.isfinite(raw_prediction):
      raise ValueError("ETA model returned a non-finite prediction")
    prediction = max(0.0, raw_prediction)
  except Exception as error:
    _log_model_failure_once(
      model_version_id,
      "ETA inference failed for model version %s (%s); using distance/speed fallback",
      model_version_id,
      type(error).__name__,
    )
    return fallback_estimate or EtaEstimate(None, "unavailable")
  return EtaEstimate(round(min(prediction, MAX_ETA_MINUTES), 1), "trained_model", model_version_id)
