import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.enums import AccountRole
from app.schemas.validators import (
  normalize_philippine_datetime,
  validate_contact_number,
  validate_driver_username,
  strip_required_text,
  validate_password_strength as _validate_password_strength,
)


class LoginRequest(BaseModel):
  username: str
  password: str
  portal: Literal["admin", "driver"]


class DriverRegistrationRequest(BaseModel):
  first_name: str = Field(min_length=1, max_length=50)
  last_name: str = Field(min_length=1, max_length=50)
  contact_number: str
  username: str | None = None
  email: EmailStr | None = None
  license_num: str = Field(min_length=1, max_length=13)
  license_expiry: datetime
  password: str

  @field_validator("first_name", "last_name", "license_num", mode="before")
  @classmethod
  def normalize_required_text(cls, value: object) -> object:
    return strip_required_text(value)

  @field_validator("contact_number")
  @classmethod
  def validate_contact_number(cls, value: str) -> str:
    return validate_contact_number(value) or value

  @field_validator("license_expiry")
  @classmethod
  def normalize_license_expiry(cls, value: datetime) -> datetime:
    return normalize_philippine_datetime(value)

  @model_validator(mode="after")
  def normalize_username(self):
    if self.username is None:
      self.username = self.contact_number
    else:
      self.username = validate_driver_username(self.username, self.contact_number)
    return self

  @field_validator("email", mode="before")
  @classmethod
  def normalize_email(cls, value: object) -> object:
    if isinstance(value, str):
      normalized = value.strip().lower()
      return normalized or None
    return value

  @field_validator("password")
  @classmethod
  def validate_registration_password(cls, value: str) -> str:
    value = _validate_password_strength(value)
    if len(value.encode("utf-8")) > 72:
      raise ValueError("Password must be no more than 72 UTF-8 bytes")
    return value


class DriverRegistrationResponse(BaseModel):
  driver_id: str
  application_status: Literal["pending"]


class TokenResponse(BaseModel):
  access_token: str
  token_type: str = "bearer"
  must_change_password: bool


class TokenPayload(BaseModel):
  """What gets encoded inside the JWT."""
  account_id: int
  role: AccountRole
  exp: int


class ChangePasswordRequest(BaseModel):
  current_password: str
  new_password: str
  confirm_password: str

  @field_validator("new_password")
  @classmethod
  def validate_password_strength(cls, value: str) -> str:
    """Require 8+ characters with lowercase, uppercase, and a digit.

    Symbols remain optional. A Python regex is used here because Pydantic's
    default regex engine intentionally does not support look-ahead patterns.
    """
    return _validate_password_strength(value)


class PasswordChangeOtpRequest(BaseModel):
  current_password: str


class PasswordChangeOtpVerify(BaseModel):
  code: str

  @field_validator("code")
  @classmethod
  def validate_code(cls, value: str) -> str:
    if not re.fullmatch(r"\d{6}", value):
      raise ValueError("Code must be exactly 6 digits")
    return value


class PasswordChangeComplete(BaseModel):
  verification_token: str
  new_password: str
  confirm_password: str

  @field_validator("new_password")
  @classmethod
  def validate_password_strength(cls, value: str) -> str:
    return _validate_password_strength(value)


class VerifyPasswordRequest(BaseModel):
  password: str


class AdminEmailChangeRequest(BaseModel):
  current_password: str
  new_email: EmailStr


class AdminEmailChangeVerify(BaseModel):
  code: str

  @field_validator("code")
  @classmethod
  def validate_code(cls, value: str) -> str:
    if not re.fullmatch(r"\d{6}", value):
      raise ValueError("Code must be exactly 6 digits")
    return value


class ForgotPasswordRequest(BaseModel):
  email: EmailStr


class ResetPasswordRequest(BaseModel):
  token: str
  new_password: str
  confirm_password: str

  @field_validator("new_password")
  @classmethod
  def validate_password_strength(cls, value: str) -> str:
    return _validate_password_strength(value)


class PasswordResetDestination(BaseModel):
  email: EmailStr | None = None
  phone: str | None = None

  @field_validator("phone", mode="before")
  @classmethod
  def normalize_phone(cls, value: str | None) -> str | None:
    if value is None or not str(value).strip():
      return None
    digits = "".join(character for character in str(value) if character.isdigit())
    if digits.startswith("63") and len(digits) == 12:
      return f"0{digits[2:]}"
    if len(digits) == 10 and digits.startswith("9"):
      return f"0{digits}"
    if len(digits) == 11 and digits.startswith("09"):
      return digits
    raise ValueError("Enter a valid 11-digit Philippine mobile number")

  @model_validator(mode="after")
  def require_one_destination(self):
    if (self.email is None) == (self.phone is None):
      raise ValueError("Provide either an email address or a phone number")
    return self


class PasswordResetCodeRequest(PasswordResetDestination):
  pass


class PasswordResetCodeVerify(PasswordResetDestination):
  code: str

  @field_validator("code")
  @classmethod
  def validate_code(cls, value: str) -> str:
    if not re.fullmatch(r"\d{6}", value):
      raise ValueError("Code must be exactly 6 digits")
    return value


class PasswordResetComplete(BaseModel):
  reset_token: str
  new_password: str
  confirm_password: str

  @field_validator("new_password")
  @classmethod
  def validate_new_password(cls, value: str) -> str:
    return _validate_password_strength(value)
