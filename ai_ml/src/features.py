"""Feature schema and validation for driver ETA training and inference."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

BACKEND_ROOT = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.eta_features import (
    MODEL_FEATURE_COLUMNS,
    REQUIRED_INPUT_COLUMNS,
    SCHEMA_VERSION,
    build_feature_dict,
)

TARGET_COLUMN = "eta_remaining_minutes"
GROUP_COLUMN = "trip_id"


def build_features(rows: pd.DataFrame | Mapping[str, Any]) -> pd.DataFrame:
    """Validate raw ETA inputs and return model-ready numeric features.

    ``local_hour`` and ``day_of_week`` must use the Ormoc/Asia-Manila clock.
    ``remaining_distance_km`` must come from matching the live GPS position to
    the assigned route geometry; straight-line distance is not suitable.
    """
    frame = rows.copy() if isinstance(rows, pd.DataFrame) else pd.DataFrame([rows])
    missing = [column for column in REQUIRED_INPUT_COLUMNS if column not in frame]
    if missing:
        raise ValueError(f"Missing ETA input columns: {', '.join(missing)}")

    raw_rows = frame.loc[:, REQUIRED_INPUT_COLUMNS].to_dict(orient="records")
    features = pd.DataFrame(
        [build_feature_dict(row) for row in raw_rows],
        index=frame.index,
        columns=MODEL_FEATURE_COLUMNS,
    )
    return features.astype(float)


def validate_training_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Check training identifiers/target and return rows with valid features."""
    missing = [column for column in (GROUP_COLUMN, TARGET_COLUMN) if column not in frame]
    if missing:
        raise ValueError(f"Training CSV is missing required columns: {', '.join(missing)}")
    features = build_features(frame)
    targets = pd.to_numeric(frame[TARGET_COLUMN], errors="coerce")
    if targets.isna().any() or not np.isfinite(targets.to_numpy(dtype=float)).all():
        raise ValueError(f"{TARGET_COLUMN} must contain finite numeric values")
    if (targets < 0).any():
        raise ValueError(f"{TARGET_COLUMN} cannot be negative")
    if frame[GROUP_COLUMN].isna().any():
        raise ValueError(f"{GROUP_COLUMN} cannot be empty")
    return features.assign(**{TARGET_COLUMN: targets.to_numpy()})
