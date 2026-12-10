"""Dependency-free ETA feature validation and transformation shared by ML and API."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

SCHEMA_VERSION = 1
REQUIRED_INPUT_COLUMNS = (
  "remaining_distance_km",
  "route_distance_km",
  "current_speed_kmh",
  "route_average_speed_kmh",
  "trip_elapsed_minutes",
  "local_hour",
  "day_of_week",
  "is_returning",
)
MODEL_FEATURE_COLUMNS = (
  "remaining_distance_km",
  "route_distance_km",
  "remaining_route_fraction",
  "current_speed_kmh",
  "route_average_speed_kmh",
  "trip_elapsed_minutes",
  "local_hour_sin",
  "local_hour_cos",
  "day_of_week_sin",
  "day_of_week_cos",
  "is_returning",
)


def build_feature_dict(row: Mapping[str, Any]) -> dict[str, float]:
  """Validate raw ETA inputs and return the schema-version-1 model features."""
  missing = [column for column in REQUIRED_INPUT_COLUMNS if column not in row]
  if missing:
    raise ValueError(f"Missing ETA input columns: {', '.join(missing)}")

  values: dict[str, float] = {}
  for column in REQUIRED_INPUT_COLUMNS:
    try:
      value = float(row[column])
    except (TypeError, ValueError, OverflowError) as error:
      raise ValueError(f"ETA inputs contain missing or non-numeric values: {column}") from error
    if not math.isfinite(value):
      raise ValueError("ETA inputs must be finite numbers")
    values[column] = value

  nonnegative = (
    "remaining_distance_km", "route_distance_km", "current_speed_kmh",
    "route_average_speed_kmh", "trip_elapsed_minutes",
  )
  if any(values[column] < 0 for column in nonnegative):
    raise ValueError("Distance, speed, and elapsed-time inputs cannot be negative")
  if values["route_distance_km"] <= 0:
    raise ValueError("route_distance_km must be greater than zero")
  if values["remaining_distance_km"] > values["route_distance_km"] * 1.05:
    raise ValueError("remaining_distance_km cannot exceed the assigned route distance")
  if not values["local_hour"].is_integer() or not 0 <= values["local_hour"] <= 23:
    raise ValueError("local_hour must be between 0 and 23")
  if not values["day_of_week"].is_integer() or not 0 <= values["day_of_week"] <= 6:
    raise ValueError("day_of_week must be between 0 (Monday) and 6 (Sunday)")
  if values["is_returning"] not in (0.0, 1.0):
    raise ValueError("is_returning must be 0 or 1")

  hour_angle = 2 * math.pi * values["local_hour"] / 24
  weekday_angle = 2 * math.pi * values["day_of_week"] / 7
  return {
    "remaining_distance_km": values["remaining_distance_km"],
    "route_distance_km": values["route_distance_km"],
    "remaining_route_fraction": min(1.0, max(0.0, values["remaining_distance_km"] / values["route_distance_km"])),
    "current_speed_kmh": values["current_speed_kmh"],
    "route_average_speed_kmh": values["route_average_speed_kmh"],
    "trip_elapsed_minutes": values["trip_elapsed_minutes"],
    "local_hour_sin": math.sin(hour_angle),
    "local_hour_cos": math.cos(hour_angle),
    "day_of_week_sin": math.sin(weekday_angle),
    "day_of_week_cos": math.cos(weekday_angle),
    "is_returning": int(values["is_returning"]),
  }
