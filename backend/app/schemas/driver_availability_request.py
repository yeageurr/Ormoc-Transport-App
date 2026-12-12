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
