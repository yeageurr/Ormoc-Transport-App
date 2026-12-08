from datetime import datetime
import re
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


class VehicleUpdate(BaseModel):
  model_config = ConfigDict(extra="forbid")

  body_color: str | None = None
  body_number: str | None = None
  plate_number: str | None = None
  condition: VehicleCondition | None = None
  registry_expiration: datetime | None = None
  is_registered: bool | None = None

  @field_validator("body_color")
  @classmethod
  def validate_update_body_color(cls, value: str | None) -> str | None:
    if value is None:
      raise ValueError("body_color cannot be empty")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
      raise ValueError("body_color must be a valid hex color, e.g. #1D9E75")
    return value.upper()

  @field_validator("body_number")
  @classmethod
  def validate_update_body_number(cls, value: str | None) -> str | None:
    if value is None:
      raise ValueError("body_number cannot be empty")
    value = value.strip()
    if not value or len(value) > 10:
      raise ValueError("body_number must be between 1 and 10 characters")
    return value

  @field_validator("plate_number")
  @classmethod
  def validate_update_plate_number(cls, value: str | None) -> str | None:
    if value is None:
      raise ValueError("plate_number cannot be empty")
    value = value.strip().upper()
    if not value or len(value) > 8:
      raise ValueError("plate_number must be between 1 and 8 characters")
    return value

  @field_validator("condition", "registry_expiration", "is_registered")
  @classmethod
  def validate_non_nullable_update_fields(cls, value):
    if value is None:
      raise ValueError("This field cannot be empty")
    return value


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


class VehicleOwnershipTransfer(BaseModel):
  new_owner_id: int
  keep_previous_owner_as_borrower: bool = False


class VehicleBorrowerCreate(BaseModel):
  borrower_id: int
