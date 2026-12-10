"""Train and evaluate the ETA regressor from real trip-progress snapshots."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import mean_absolute_error, median_absolute_error

try:
    from .features import (
        GROUP_COLUMN,
        MODEL_FEATURE_COLUMNS,
        SCHEMA_VERSION,
        TARGET_COLUMN,
        build_features,
        validate_training_frame,
    )
    from .leg_eligibility import (
        EligibilityThresholds,
        load_and_validate_manifest,
        print_manifest_summary,
        summarize_legs,
    )
except ImportError:  # Support ``python src/train_model.py`` from ai_ml/.
    from features import (
        GROUP_COLUMN,
        MODEL_FEATURE_COLUMNS,
        SCHEMA_VERSION,
        TARGET_COLUMN,
        build_features,
        validate_training_frame,
    )
    from leg_eligibility import (
        EligibilityThresholds,
        load_and_validate_manifest,
        print_manifest_summary,
        summarize_legs,
    )

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_PATH = PROJECT_ROOT / "data" / "trips_export.csv"
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "eta_model.joblib"
MIN_TRIPS = 30
MIN_SNAPSHOTS = 200


LEG_METADATA_COLUMNS = (
    "route_key",
    "is_complete",
    "time_arrived",
    "completion_reason",
    "is_test",
    "duration_minutes",
    "gps_ping_count",
    "matched_ping_count",
)


def _validate_export_eligibility(
    raw: pd.DataFrame,
    manifest: dict[str, object],
) -> pd.DataFrame:
    missing = [column for column in LEG_METADATA_COLUMNS if column not in raw.columns]
    if missing:
        raise ValueError(
            "Training CSV lacks eligibility metadata columns: "
            f"{', '.join(missing)}. Re-export the training data."
        )
    thresholds = EligibilityThresholds(**manifest["thresholds"])
    records: list[dict[str, object]] = []
    for trip_id, group in raw.groupby(GROUP_COLUMN, sort=False, dropna=False):
        record: dict[str, object] = {"trip_id": trip_id}
        for column in LEG_METADATA_COLUMNS:
            values = group[column].drop_duplicates()
            if len(values) != 1:
                raise ValueError(
                    f"Eligibility metadata is inconsistent within trip {trip_id}: {column}"
                )
            value = values.iloc[0]
            if pd.isna(value):
                value = None
            record[column] = value
        records.append(record)

    summary = summarize_legs(records, thresholds)
    if summary["removed_trips"]:
        raise ValueError(
            "Training CSV contains trips excluded by its eligibility metadata: "
            f"{summary['removed_trips'][:10]}. Re-export the training data."
        )
    if summary["eligible_leg_count"] != manifest.get("eligible_leg_count"):
        raise ValueError(
            "Eligibility manifest eligible-leg count does not match the CSV: "
            f"manifest={manifest.get('eligible_leg_count')}, "
            f"csv={summary['eligible_leg_count']}. Re-export the training data."
        )
    if summary["eligible_legs_per_route"] != manifest.get("eligible_legs_per_route"):
        raise ValueError(
            "Eligibility manifest route counts do not match the CSV. Re-export the training data."
        )
    eligible_ids = {str(leg["trip_id"]) for leg in summary["eligible_legs"]}
    return raw.loc[raw[GROUP_COLUMN].astype(str).isin(eligible_ids)].copy()


def train(
    data_path: Path,
    model_path: Path,
    manifest_path: Path | None = None,
) -> dict[str, object]:
    try:
        raw = pd.read_csv(data_path)
    except pd.errors.EmptyDataError as error:
        raise ValueError(f"No ETA training rows found in {data_path}") from error
    manifest_path = manifest_path or data_path.with_suffix(".manifest.json")
    manifest = load_and_validate_manifest(manifest_path, csv_row_count=len(raw))
    print_manifest_summary(manifest, prefix="Training eligibility")
    if raw.empty:
        raise ValueError(f"No ETA training rows found in {data_path}")

    raw = _validate_export_eligibility(raw, manifest)
    prepared = validate_training_frame(raw)
    trip_groups = raw[GROUP_COLUMN].astype(str)
    unique_trips = trip_groups.nunique()
    if unique_trips < MIN_TRIPS:
        raise ValueError(
            f"Need at least {MIN_TRIPS} distinct trips before training; found {unique_trips}."
        )
    if len(prepared) < MIN_SNAPSHOTS:
        raise ValueError(
            f"Need at least {MIN_SNAPSHOTS} valid progress snapshots; found {len(prepared)}."
        )

    x = build_features(raw)
    y = prepared[TARGET_COLUMN]
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_indices, validation_indices = next(splitter.split(x, y, groups=trip_groups))

    estimator = HistGradientBoostingRegressor(
        loss="absolute_error",
        learning_rate=0.06,
        max_iter=250,
        max_leaf_nodes=15,
        l2_regularization=1.0,
        random_state=42,
    )
    estimator.fit(x.iloc[train_indices], y.iloc[train_indices])
    validation_prediction = estimator.predict(x.iloc[validation_indices]).clip(0)
    metrics = {
        "validation_mae_minutes": round(float(mean_absolute_error(y.iloc[validation_indices], validation_prediction)), 2),
        "validation_median_absolute_error_minutes": round(float(median_absolute_error(y.iloc[validation_indices], validation_prediction)), 2),
        "training_trip_count": int(trip_groups.iloc[train_indices].nunique()),
        "validation_trip_count": int(trip_groups.iloc[validation_indices].nunique()),
        "snapshot_count": int(len(raw)),
    }

    # Refit on all eligible trips only after the held-out trip evaluation.
    estimator.fit(x, y)
    bundle = {
        "schema_version": SCHEMA_VERSION,
        "feature_columns": list(MODEL_FEATURE_COLUMNS),
        "estimator": estimator,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "metrics": metrics,
    }
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, model_path)
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_PATH)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--manifest", type=Path, default=None)
    args = parser.parse_args()
    metrics = train(args.data, args.model, args.manifest)
    print(json.dumps({"model_path": str(args.model), **metrics}, indent=2))


if __name__ == "__main__":
    main()
