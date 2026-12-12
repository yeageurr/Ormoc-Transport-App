from typing import Any

from pydantic import BaseModel


class DriverHeartbeatResponse(BaseModel):
  active: bool
  pending_request: dict[str, Any] | None = None
