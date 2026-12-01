from datetime import datetime
import re

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator, model_validator

from app.enums import AccountStatus, AccountRole, VehicleCondition
from app.schemas.vehicle import VehicleBase, VehicleResponse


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
    if not re.fullmatch(r"\d{11}", value):
      raise ValueError("Contact number must be exactly 11 digits")
    return value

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
    if value is not None and not re.fullmatch(r"\d{11}", value):
      raise ValueError("Contact number must be exactly 11 digits")
    return value


class UserUpdateResponse(UserResponse):
  email_verification_pending: bool = False
  pending_email: EmailStr | None = None


class EmailOtpVerify(BaseModel):
  code: str

  @field_validator("code")
  @classmethod
  def validate_code(cls, value: str) -> str:
    if not re.fullmatch(r"\d{6}", value):
      raise ValueError("Code must be exactly 6 digits")
    return value


class DriverAdminUpdate(BaseModel):
  """Admin-managed driver profile and assigned-vehicle details."""
  first_name: str | None = None
  last_name: str | None = None
  contact_number: str | None = None
  email: EmailStr | None = None
  license_num: str | None = None
  license_expiry: datetime | None = None
  vehicle_plate_number: str | None = None
  vehicle_body_number: str | None = None
  vehicle_body_color: str | None = None
  vehicle_registry_expiration: datetime | None = None
  vehicle_condition: VehicleCondition | None = None
  vehicle_is_registered: bool | None = None

  @field_validator("first_name", "last_name")
  @classmethod
  def validate_personal_name(cls, value: str | None) -> str:
    if value is None:
      raise ValueError("Name cannot be empty")
    value = value.strip()
    if not value or len(value) > 50:
      raise ValueError("Name must be between 1 and 50 characters")
    return value

  @field_validator("contact_number")
  @classmethod
  def validate_contact_number(cls, value: str | None) -> str:
    if value is None or not re.fullmatch(r"\d{11}", value):
      raise ValueError("Contact number must be exactly 11 digits")
    return value

  @field_validator("email")
  @classmethod
  def validate_email_length(cls, value: EmailStr | None) -> EmailStr | None:
    if value is not None and len(str(value)) > 255:
      raise ValueError("Email address cannot exceed 255 characters")
    return value

  @field_validator("license_num")
  @classmethod
  def validate_license_num(cls, value: str | None) -> str | None:
    if value is None:
      raise ValueError("License number cannot be empty")
    value = value.strip()
    if not value or len(value) > 13:
      raise ValueError("License number must be between 1 and 13 characters")
    return value

  @field_validator("vehicle_plate_number")
  @classmethod
  def validate_vehicle_plate_number(cls, value: str | None) -> str | None:
    if value is None:
      raise ValueError("Vehicle plate number cannot be empty")
    value = value.strip().upper()
    if not value or len(value) > 8:
      raise ValueError("Vehicle plate number must be between 1 and 8 characters")
    return value

  @field_validator("license_expiry")
  @classmethod
  def validate_license_expiry(cls, value: datetime | None) -> datetime:
    if value is None:
      raise ValueError("License expiry date is required")
    return value

  @field_validator("vehicle_body_number")
  @classmethod
  def validate_vehicle_body_number(cls, value: str | None) -> str:
    if value is None:
      raise ValueError("Vehicle body number cannot be empty")
    value = value.strip()
    if not value or len(value) > 10:
      raise ValueError("Vehicle body number must be between 1 and 10 characters")
    return value

  @field_validator("vehicle_body_color")
  @classmethod
  def validate_vehicle_body_color(cls, value: str | None) -> str:
    if value is None or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
      raise ValueError("Vehicle body color must be a six-digit hex color")
    return value.upper()

  @field_validator("vehicle_registry_expiration")
  @classmethod
  def validate_vehicle_registry_expiration(cls, value: datetime | None) -> datetime:
    if value is None:
      raise ValueError("Vehicle registration expiry date is required")
    return value

  @field_validator("vehicle_condition")
  @classmethod
  def validate_vehicle_condition(cls, value: VehicleCondition | None) -> VehicleCondition:
    if value is None:
      raise ValueError("Vehicle condition is required")
    return value

  @field_validator("vehicle_is_registered")
  @classmethod
  def validate_vehicle_registration_state(cls, value: bool | None) -> bool:
    if value is None:
      raise ValueError("Vehicle registration status is required")
    return value
