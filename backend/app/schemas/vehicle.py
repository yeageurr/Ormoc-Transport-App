from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.enums import AccountRole, AccountStatus, VehicleCondition, VehicleActivityStatus


class VehicleBase(BaseModel):
  body_color: str  # hex, e.g. "#1D9E75"
  body_number: str
  plate_number: str
  vehicle_type: str
  registry_expiration: datetime

  @field_validator("body_color")
  @classmethod
  def validate_hex_color(cls, v: str) -> str:
    import re
    if not re.match(r"^#[0-9A-Fa-f]{6}$", v):
      raise ValueError("body_color must be a valid hex color, e.g. #1D9E75")
    return v


class VehicleCreate(VehicleBase):
  owner_id: int  # must reference a driver with no vehicle already linked


class VehicleOwnerSummary(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  user_id: int
  first_name: str
  last_name: str


class VehicleAdminDriverSummary(VehicleOwnerSummary):
  driver_id: str
  contact_number: str
  role: AccountRole
  account_status: AccountStatus


class VehicleResponse(VehicleBase):
  model_config = ConfigDict(from_attributes=True)

  vehicle_id: int
  owner_id: int
  borrower_id: int | None = None  # Compatibility: first borrower, when present.
  borrower_ids: list[int] = Field(default_factory=list)
  owner: VehicleOwnerSummary | None = None
  condition: VehicleCondition
  activity_status: VehicleActivityStatus
  is_registered: bool
  created_on: datetime
  updated_on: datetime | None = None


class VehicleAdminResponse(VehicleResponse):
  """Vehicle details with the primary owner and current borrower assignments."""
  owner: VehicleAdminDriverSummary
  borrowers: list[VehicleAdminDriverSummary] = Field(default_factory=list)
  verification_status: Literal["pending", "verified", "rejected"]
  rejection_reason: str | None
  reviewed_at: datetime | None
  is_listed_for_borrow: bool


class DriverVehicleAvailabilityResponse(BaseModel):
  """Display-only explanation of the driver's active vehicle state."""

  status: Literal[
    "available",
    "lent_out",
    "no_vehicle",
    "pending_verification",
    "rejected_verification",
  ]
