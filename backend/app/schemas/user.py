from datetime import date, datetime
from typing import Literal
import re
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.enums import AccountStatus, AccountRole
from app.schemas.vehicle import VehicleBase, VehicleResponse
from app.schemas.validators import (
  normalize_philippine_datetime,
  normalize_driver_username,
  strip_required_text,
  validate_contact_number as _validate_contact_number,
)


# ---------- Account ----------

class AccountBase(BaseModel):
  username: str
  role: AccountRole


class AccountResponse(AccountBase):
  model_config = ConfigDict(from_attributes=True)

  account_id: int
  account_code: str
  status: AccountStatus
  created_on: datetime
  last_login: datetime
  must_change_password: bool


# ---------- User (profile) ----------

class UserBase(BaseModel):
  first_name: str
  last_name: str
  contact_number: str
  email: EmailStr | None = None
  license_num: str
  license_expiry: datetime


class DriverCreate(UserBase):
  password: str | None = None
  vehicle: VehicleBase | None = None
  vehicle_id: int | None = None

  @field_validator("contact_number")
  @classmethod
  def validate_contact_number(cls, value: str) -> str:
    return _validate_contact_number(value) or value

  @model_validator(mode="after")
  def validate_vehicle_choice(self):
    if (self.vehicle is None) == (self.vehicle_id is None):
      raise ValueError("Choose exactly one: create a new vehicle or pick an existing vehicle")
    return self


class UserResponse(UserBase):
  model_config = ConfigDict(from_attributes=True)

  user_id: int
  driver_id: str
  vehicle_plate_number: str | None = None
  account: AccountResponse


class DriverAdminResponse(UserResponse):
  """Driver profile plus the assigned vehicle details for admin management."""
  application_status: Literal["pending", "approved", "rejected"]
  vehicle_details: VehicleResponse | None = None


class UserUpdate(BaseModel):
  """Driver self-edit. Changing the login phone or email requires current-password verification."""
  first_name: str | None = None
  last_name: str | None = None
  email: EmailStr | None = None
  contact_number: str | None = None
  current_password: str | None = None

  @field_validator("contact_number")
  @classmethod
  def validate_contact_number(cls, value: str | None) -> str | None:
    return _validate_contact_number(value)


class UserUpdateResponse(UserResponse):
  email_verification_pending: bool = False
  pending_email: EmailStr | None = None


class DriverApplicationResubmitRequest(BaseModel):
  first_name: str | None = Field(default=None, min_length=1, max_length=50)
  last_name: str | None = Field(default=None, min_length=1, max_length=50)
  contact_number: str | None = None
  email: EmailStr | None = None
  license_num: str | None = Field(default=None, min_length=1, max_length=13)
  license_expiry: datetime | None = None
  username: str | None = None

  @field_validator("first_name", "last_name", "license_num", mode="before")
  @classmethod
  def normalize_required_text(cls, value: object) -> object:
    return strip_required_text(value)

  @field_validator("contact_number")
  @classmethod
  def validate_contact_number(cls, value: str | None) -> str | None:
    return _validate_contact_number(value)

  @field_validator("email", mode="before")
  @classmethod
  def normalize_email(cls, value: object) -> object:
    if isinstance(value, str):
      normalized = value.strip().lower()
      return normalized or None
    return value

  @field_validator("username", mode="before")
  @classmethod
  def normalize_username(cls, value: object) -> object:
    if value is None:
      return None
    return normalize_driver_username(value)

  @field_validator("license_expiry")
  @classmethod
  def normalize_license_expiry(cls, value: datetime | None) -> datetime | None:
    if value is None:
      return None
    return normalize_philippine_datetime(value)

  @model_validator(mode="after")
  def reject_null_required_fields(self):
    for field_name in (
      "first_name",
      "last_name",
      "contact_number",
      "license_num",
      "license_expiry",
    ):
      if field_name in self.model_fields_set and getattr(self, field_name) is None:
        raise ValueError(f"{field_name} cannot be null")
    return self


class DriverApplicationResubmitResponse(BaseModel):
  driver_id: str
  application_status: Literal["pending"]


class DriverApplicationStatusResponse(BaseModel):
  application_status: Literal["pending", "approved", "rejected"]
  has_selfie: bool
  submitted_at: datetime | None
  rejection_reason: str | None
  followup_available_at: datetime | None
  followup_cooldown_until: datetime | None
  can_follow_up: bool
  server_time: datetime
  first_name: str | None = None
  last_name: str | None = None
  contact_number: str | None = None
  email: str | None = None
  license_num: str | None = None
  license_expiry: date | None = None
  username: str | None = None


class DriverApplicationFollowupResponse(BaseModel):
  followup_cooldown_until: datetime


class EmailOtpVerify(BaseModel):
  code: str

  @field_validator("code")
  @classmethod
  def validate_code(cls, value: str) -> str:
    if not re.fullmatch(r"\d{6}", value):
      raise ValueError("Code must be exactly 6 digits")
    return value
