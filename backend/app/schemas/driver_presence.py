from datetime import datetime

from pydantic import BaseModel


class DriverPendingRequest(BaseModel):
  request_id: int
  route_id: int
  expires_at: datetime


class DriverHeartbeatResponse(BaseModel):
  active: bool
  pending_request: DriverPendingRequest | None = None
