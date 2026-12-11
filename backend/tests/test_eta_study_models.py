from app.models.eta_evaluation_run import EtaEvaluationRun
from app.models.eta_model_version import EtaModelVersion
from app.models.eta_prediction import EtaPrediction
from app.models.gps_log import GpsLog


def constraint_sql(table):
    return " ".join(
        str(constraint.sqltext)
        for constraint in table.constraints
        if getattr(constraint, "sqltext", None) is not None
    )


def test_model_version_fields_and_algorithm_check():
    table = EtaModelVersion.__table__

    assert table.c.sklearn_version.type.length == 32
    assert table.c.artifact_path.type.length == 500
    assert table.c.is_active.nullable is False
    assert "hgbr" in constraint_sql(table)
    assert "random_forest" in constraint_sql(table)
    assert "ridge" not in constraint_sql(table)


def test_prediction_nullable_fields_and_constraints():
    table = EtaPrediction.__table__

    assert table.c.predicted_at.nullable is True
    assert table.c.features.nullable is True
    assert table.c.remaining_distance_km.nullable is True
    assert table.c.baseline_eta_minutes.nullable is True
    assert table.c.error_seconds.type.precision == 12
    assert table.c.error_seconds.type.scale == 3
    assert {(c.name, tuple(column.name for column in c.columns)) for c in table.constraints if c.__class__.__name__ == "UniqueConstraint"} == {
        ("uq_eta_predictions_trip_gps_log", ("trip_id", "gps_log_id")),
    }
    checks = constraint_sql(table)
    assert "predicted_eta_minutes IS NOT NULL" in checks
    assert "failure_reason IS NOT NULL" in checks
    assert "model_version_id IS NOT NULL" in checks


def test_evaluation_run_checks_and_metrics_status_rule():
    table = EtaEvaluationRun.__table__
    checks = constraint_sql(table)

    assert "ridge" in checks
    assert "status IN ('completed', 'skipped')" in checks
    assert "status <> 'completed' OR" in checks
    assert table.c.notes.nullable is True


def test_gps_trip_recorded_at_index_is_present():
    assert any(
        index.name == "ix_gps_logs_trip_id_recorded_at"
        and [column.name for column in index.columns] == ["trip_id", "recorded_at"]
        for index in GpsLog.__table__.indexes
    )
