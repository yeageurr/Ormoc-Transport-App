from datetime import datetime, timezone
from pathlib import Path
import sys

import pandas as pd
import pytest

AI_ML_SRC = Path(__file__).resolve().parents[2] / "ai_ml" / "src"
sys.path.insert(0, str(AI_ML_SRC))

from train_model import filter_legs_before_cutoff, parse_cutoff  # noqa: E402


def test_parse_cutoff_requires_timezone_and_normalizes_to_utc():
  assert parse_cutoff("2026-12-10T08:00:00+08:00") == datetime(2026, 12, 10, 0, tzinfo=timezone.utc)
  with pytest.raises(ValueError, match="include a timezone"):
    parse_cutoff("2026-12-10T08:00:00")


def test_cutoff_keeps_whole_legs_that_arrived_before_cutoff():
  raw = pd.DataFrame([
    {"trip_id": 1, "time_arrived": "2026-12-09T23:59:00+00:00", "sample": 1},
    {"trip_id": 1, "time_arrived": "2026-12-09T23:59:00+00:00", "sample": 2},
    {"trip_id": 2, "time_arrived": "2026-12-10T00:00:00+00:00", "sample": 3},
  ])

  filtered, excluded = filter_legs_before_cutoff(raw, datetime(2026, 12, 10, tzinfo=timezone.utc))

  assert filtered["trip_id"].tolist() == [1, 1]
  assert excluded == ["2"]
