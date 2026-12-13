from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DriverAvailabilityRequestCreate(BaseModel):
  driver_id: int = Field(description="Internal users.user_id of the driver to ask.")


class DriverAvailabilityRequestResponse(BaseModel):
  request_id: int
  driver_id: int
  route_id: int
  status: str
  expires_at: datetime


class DriverAvailabilityRequestRespond(BaseModel):
  action: Literal["confirm", "decline"]


class DriverAvailabilityRequestResponded(BaseModel):
  request_id: int
  status: Literal["confirmed", "declined"]
  responded_at: datetime
  expires_at: datetime


class RouteAvailabilityResponse(BaseModel):
  route_id: int
  available_count: int


class AdminAvailabilityDriver(BaseModel):
  user_id: int
  driver_code: str
  name: str
  route_id: int | None
  last_seen_at: datetime
  on_trip: bool
  request_status: Literal["pending", "confirmed", "declined", "expired"] | None
  request_expires_at: datetime | None
  can_ask: bool
  ask_blocked_reason: Literal["trip_in_progress", "no_previous_trip", "request_pending"] | None


class AdminAvailabilityOverview(BaseModel):
  drivers: list[AdminAvailabilityDriver]
  routes: list[RouteAvailabilityResponse]
