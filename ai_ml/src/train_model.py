"""Train and evaluate the ETA regressor from real trip-progress snapshots."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

AI_ML_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = AI_ML_ROOT.parent
BACKEND_ROOT = REPOSITORY_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal  # noqa: E402
from app.models.eta_model_version import EtaModelVersion  # noqa: E402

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

DEFAULT_DATA_PATH = AI_ML_ROOT / "data" / "trips_export.csv"
DEFAULT_VERSION_DIR = BACKEND_ROOT / "app" / "eta_models" / "versions"
MIN_TRIPS = 30
MIN_SNAPSHOTS = 200
REQUIRED_THRESHOLD_KEYS = frozenset(("min_minutes", "max_minutes", "min_pings", "min_matched_pings"))
HGBR_PARAMS = {
    "loss": "absolute_error",
    "learning_rate": 0.06,
    "max_iter": 250,
    "max_leaf_nodes": 15,
    "l2_regularization": 1.0,
    "random_state": 42,
}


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


def _validate_manifest_thresholds(path: Path) -> EligibilityThresholds:
    """Require the complete export policy before the shared loader normalizes it."""
    if not path.is_file():
        raise ValueError(
            f"Eligibility manifest is required but missing: {path}. "
            "Re-export the training data before training."
        )
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        values = manifest["thresholds"]
        if not isinstance(values, dict):
            raise TypeError("thresholds must be an object")
        missing = REQUIRED_THRESHOLD_KEYS - values.keys()
        unexpected = values.keys() - REQUIRED_THRESHOLD_KEYS
        if missing or unexpected:
            raise ValueError(
                f"threshold keys must be exactly {sorted(REQUIRED_THRESHOLD_KEYS)}; "
                f"missing={sorted(missing)}, unexpected={sorted(unexpected)}"
            )
        return EligibilityThresholds(**values)
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise ValueError(f"Eligibility manifest is missing or has invalid thresholds: {error}") from error


def _normalize_route_counts(route_counts: object) -> object:
    """Treat an omitted route and an explicit zero-eligible route as equal."""
    if not isinstance(route_counts, dict):
        return route_counts
    return {route: count for route, count in route_counts.items() if count != 0}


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
    if _normalize_route_counts(summary["eligible_legs_per_route"]) != _normalize_route_counts(
        manifest.get("eligible_legs_per_route")
    ):
        raise ValueError(
            "Eligibility manifest route counts do not match the CSV. Re-export the training data."
        )
    eligible_ids = {str(leg["trip_id"]) for leg in summary["eligible_legs"]}
    return raw.loc[raw[GROUP_COLUMN].astype(str).isin(eligible_ids)].copy()


def parse_cutoff(value: str | datetime | None) -> datetime:
    """Parse an ISO-8601 cutoff; naive dates are rejected to avoid timezone guessing."""
    if value is None:
        return datetime.now(timezone.utc)
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("--cutoff must include a timezone, for example 2026-12-10T00:00:00Z")
    return parsed.astimezone(timezone.utc)


def filter_legs_before_cutoff(raw: pd.DataFrame, cutoff: datetime) -> tuple[pd.DataFrame, list[str]]:
    """Keep whole eligible trip legs whose recorded arrival is strictly before cutoff."""
    if "time_arrived" not in raw.columns:
        raise ValueError("Training CSV lacks time_arrived metadata; re-export with Part 1 eligibility data.")
    keep_ids: set[str] = set()
    excluded_ids: list[str] = []
    for trip_id, group in raw.groupby(GROUP_COLUMN, sort=False, dropna=False):
        arrivals = group["time_arrived"].drop_duplicates()
        if len(arrivals) != 1 or pd.isna(arrivals.iloc[0]):
            raise ValueError(f"Trip {trip_id} has missing or inconsistent time_arrived metadata")
        arrival_value = arrivals.iloc[0]
        arrival = arrival_value.to_pydatetime() if hasattr(arrival_value, "to_pydatetime") else arrival_value
        if isinstance(arrival, str):
            arrival = datetime.fromisoformat(arrival.replace("Z", "+00:00"))
        if not isinstance(arrival, datetime) or arrival.tzinfo is None:
            raise ValueError(f"Trip {trip_id} time_arrived must include a timezone")
        if arrival.astimezone(timezone.utc) < cutoff:
            keep_ids.add(str(trip_id))
        else:
            excluded_ids.append(str(trip_id))
    return raw.loc[raw[GROUP_COLUMN].astype(str).isin(keep_ids)].copy(), excluded_ids


def _save_versioned_bundle(
    bundle: dict[str, object],
    *,
    cutoff: datetime,
    n_training_trips: int,
    n_training_snapshots: int,
    sklearn_version: str,
    metrics: dict[str, object],
    versions_dir: Path,
    session_factory=SessionLocal,
) -> tuple[int, Path, str]:
    """Reserve an ID, save its immutable artifact, and register that artifact."""
    from sqlalchemy import text

    import joblib

    db = session_factory()
    artifact_path: Path | None = None
    try:
        version_id = int(db.execute(text(
            "SELECT nextval(pg_get_serial_sequence('eta_model_versions', 'version_id'))"
        )).scalar_one())
        filename = f"eta_hgbr_v{version_id}.joblib"
        artifact_path = versions_dir / filename
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        bundle["model_version_id"] = version_id
        joblib.dump(bundle, artifact_path)
        relative_path = artifact_path.relative_to(BACKEND_ROOT).as_posix()
        trained_at = datetime.now(timezone.utc)
        db.add(EtaModelVersion(
            version_id=version_id,
            algorithm="hgbr",
            trained_at=trained_at,
            schema_version=SCHEMA_VERSION,
            n_training_trips=n_training_trips,
            n_training_snapshots=n_training_snapshots,
            data_cutoff=cutoff,
            sklearn_version=sklearn_version,
            artifact_path=relative_path,
            metrics=metrics,
            is_active=False,
        ))
        db.commit()
        return version_id, artifact_path, relative_path
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def train(
    data_path: Path,
    manifest_path: Path | None = None,
    *,
    cutoff: str | datetime | None = None,
    min_trips: int = MIN_TRIPS,
    versions_dir: Path = DEFAULT_VERSION_DIR,
    session_factory=SessionLocal,
) -> dict[str, object]:
    cutoff_at = parse_cutoff(cutoff)
    try:
        raw = pd.read_csv(data_path)
    except pd.errors.EmptyDataError as error:
        raise ValueError(f"No ETA training rows found in {data_path}") from error
    manifest_path = manifest_path or data_path.with_suffix(".manifest.json")
    _validate_manifest_thresholds(manifest_path)
    manifest = load_and_validate_manifest(manifest_path, csv_row_count=len(raw))
    print_manifest_summary(manifest, prefix="Training eligibility")
    if raw.empty:
        raise ValueError(f"No ETA training rows found in {data_path}")

    raw = _validate_export_eligibility(raw, manifest)
    raw, cutoff_excluded_ids = filter_legs_before_cutoff(raw, cutoff_at)
    print(f"Data cutoff (exclusive upper bound): {cutoff_at.isoformat()}")
    print(f"Eligible trips excluded by cutoff: {len(cutoff_excluded_ids)}")
    if not raw.empty:
        print(f"Cutoff-excluded trip IDs: {', '.join(cutoff_excluded_ids)}")
    if raw.empty:
        raise ValueError("No eligible trip legs arrived before the selected cutoff")

    prepared = validate_training_frame(raw)
    trip_groups = raw[GROUP_COLUMN].astype(str)
    unique_trips = trip_groups.nunique()
    if unique_trips < min_trips:
        raise ValueError(
            f"Need at least {min_trips} distinct trips before training; found {unique_trips}."
        )
    if len(prepared) < MIN_SNAPSHOTS:
        raise ValueError(
            f"Need at least {MIN_SNAPSHOTS} valid progress snapshots; found {len(prepared)}."
        )

    try:
        import joblib  # noqa: F401
        import sklearn
        from sklearn.ensemble import HistGradientBoostingRegressor
        from sklearn.metrics import mean_absolute_error, median_absolute_error
        from sklearn.model_selection import GroupShuffleSplit
    except ImportError as error:
        raise RuntimeError(
            "ETA training dependencies are missing. Install ai_ml/requirements.txt in the selected venv."
        ) from error

    x = build_features(raw)
    y = prepared[TARGET_COLUMN]
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_indices, validation_indices = next(splitter.split(x, y, groups=trip_groups))

    estimator = HistGradientBoostingRegressor(**HGBR_PARAMS)
    estimator.fit(x.iloc[train_indices], y.iloc[train_indices])
    validation_prediction = estimator.predict(x.iloc[validation_indices]).clip(0)
    metrics = {
        "validation_mae_minutes": round(float(mean_absolute_error(y.iloc[validation_indices], validation_prediction)), 2),
        "validation_median_absolute_error_minutes": round(float(median_absolute_error(y.iloc[validation_indices], validation_prediction)), 2),
        "training_trip_count": int(trip_groups.iloc[train_indices].nunique()),
        "validation_trip_count": int(trip_groups.iloc[validation_indices].nunique()),
        "snapshot_count": int(len(raw)),
        "n_training_trips_after_cutoff": int(unique_trips),
        "n_training_snapshots_after_cutoff": int(len(x)),
        # Persist the exact training legs so later live comparisons can
        # reproduce the same cutoff and membership for other algorithms.
        "training_trip_ids": sorted(int(trip_id) for trip_id in trip_groups.unique()),
        "data_cutoff": cutoff_at.isoformat(),
        "sklearn_version": sklearn.__version__,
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
    version_id, model_path, relative_path = _save_versioned_bundle(
        bundle,
        cutoff=cutoff_at,
        n_training_trips=int(unique_trips),
        n_training_snapshots=int(len(x)),
        sklearn_version=sklearn.__version__,
        metrics=metrics,
        versions_dir=versions_dir,
        session_factory=session_factory,
    )
    return {"version_id": version_id, "model_path": str(model_path), "artifact_path": relative_path, **metrics}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_PATH)
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--cutoff", type=str, default=None, help="Exclusive ISO-8601 trip-arrival cutoff with timezone.")
    parser.add_argument("--min-trips", type=int, default=MIN_TRIPS)
    args = parser.parse_args()
    if args.min_trips < 1:
        parser.error("--min-trips must be at least 1")
    metrics = train(args.data, args.manifest, cutoff=args.cutoff, min_trips=args.min_trips)
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
