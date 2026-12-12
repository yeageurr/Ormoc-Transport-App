from datetime import datetime

from pydantic import BaseModel, Field


class DriverAvailabilityRequestCreate(BaseModel):
  driver_id: int = Field(description="Internal users.user_id of the driver to ask.")


class DriverAvailabilityRequestResponse(BaseModel):
  request_id: int
  driver_id: int
  route_id: int
  status: str
  expires_at: datetime
