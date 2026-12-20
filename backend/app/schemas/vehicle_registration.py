from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class VehicleRegistrationResponse(BaseModel):
  vehicle_id: int
  verification_status: Literal["pending"]


class VehicleRegistrationStatusResponse(BaseModel):
  vehicle_id: int
  plate_number: str
  body_number: str
  body_color: str
  vehicle_type: str
  registry_expiration: datetime
  verification_status: Literal["pending", "verified", "rejected"]
  rejection_reason: str | None
  reviewed_at: datetime | None
  has_document: bool


class VehicleRegistrationDocumentResponse(BaseModel):
  url: str
  expires_in: int
