from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


VehicleVerificationStatus = Literal["pending", "verified", "rejected"]


class VehicleRegistrationOwnerSummary(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  user_id: int
  first_name: str
  last_name: str
  contact_number: str


class VehicleRegistrationOwnerDetail(VehicleRegistrationOwnerSummary):
  driver_id: str
  email: str | None
  license_num: str
  license_expiry: datetime
  application_status: Literal["pending", "approved", "rejected"]
  submitted_at: datetime | None
  last_followup_at: datetime | None
  reviewed_at: datetime | None
  rejection_reason: str | None


class VehicleRegistrationItem(BaseModel):
  vehicle_id: int
  plate_number: str
  body_number: str
  body_color: str
  vehicle_type: str
  registry_expiration: datetime
  verification_status: VehicleVerificationStatus
  rejection_reason: str | None
  created_on: datetime
  reviewed_at: datetime | None
  has_document: bool
  owner: VehicleRegistrationOwnerSummary


class VehicleRegistrationDetail(VehicleRegistrationItem):
  owner: VehicleRegistrationOwnerDetail


class VehicleRegistrationListResponse(BaseModel):
  items: list[VehicleRegistrationItem]
  total: int
  page: int
  limit: int


class VehicleRegistrationReviewResponse(BaseModel):
  vehicle_id: int
  verification_status: Literal["verified", "rejected"]


class VehicleRegistrationRejectRequest(BaseModel):
  reason: str = Field(min_length=1, max_length=500)

  @field_validator("reason", mode="before")
  @classmethod
  def strip_reason(cls, value: object) -> object:
    return value.strip() if isinstance(value, str) else value
