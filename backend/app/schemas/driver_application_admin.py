from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


ApplicationStatus = Literal["pending", "approved", "rejected"]


class DriverApplicationItem(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  user_id: int
  driver_id: str
  first_name: str
  last_name: str
  contact_number: str
  email: str | None
  license_num: str
  license_expiry: datetime
  application_status: ApplicationStatus
  submitted_at: datetime | None
  last_followup_at: datetime | None
  reviewed_at: datetime | None
  rejection_reason: str | None


class DriverApplicationDetail(DriverApplicationItem):
  has_license_photo: bool
  has_selfie: bool


class DriverApplicationLicensePhotoUrlResponse(BaseModel):
  url: str
  expires_in: int


class DriverApplicationListResponse(BaseModel):
  items: list[DriverApplicationItem]
  total: int
  page: int
  limit: int


class DriverApplicationReviewResponse(BaseModel):
  user_id: int
  application_status: Literal["approved", "rejected"]


class DriverApplicationRejectRequest(BaseModel):
  reason: str = Field(min_length=1, max_length=500)

  @field_validator("reason", mode="before")
  @classmethod
  def strip_reason(cls, value: object) -> object:
    return value.strip() if isinstance(value, str) else value
