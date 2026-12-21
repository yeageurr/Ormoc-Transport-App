import re
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo


PH_TIMEZONE = ZoneInfo("Asia/Manila")
LICENSE_VISIBLE_PREFIX = 3
LICENSE_VISIBLE_SUFFIX = 3
LICENSE_MIN_PARTIAL_LENGTH = LICENSE_VISIBLE_PREFIX + LICENSE_VISIBLE_SUFFIX + 4


def normalize_philippine_datetime(value: datetime) -> datetime:
  """Interpret naive datetimes as Philippine local time; preserve aware inputs."""
  if value.tzinfo is None:
    return value.replace(tzinfo=PH_TIMEZONE)
  return value


def philippine_date_from_stored_datetime(value: datetime | None) -> date | None:
  """Convert a stored timestamp to its Philippine calendar date.

  Legacy naive stored values follow the commuter profile convention and are
  treated as UTC before conversion.
  """
  if value is None:
    return None
  if value.tzinfo is None:
    value = value.replace(tzinfo=timezone.utc)
  return value.astimezone(PH_TIMEZONE).date()


def mask_license_number(license_number: str | None) -> str:
  """Mask a license while retaining its ends only when four chars stay hidden."""
  if license_number is None:
    return ""
  if len(license_number) < LICENSE_MIN_PARTIAL_LENGTH:
    return "•" * len(license_number)
  hidden_length = len(license_number) - LICENSE_VISIBLE_PREFIX - LICENSE_VISIBLE_SUFFIX
  return (
    license_number[:LICENSE_VISIBLE_PREFIX]
    + "•" * hidden_length
    + license_number[-LICENSE_VISIBLE_SUFFIX:]
  )


def validate_contact_number(value: str | None) -> str | None:
  if value is not None and not re.fullmatch(r"\d{11}", value):
    raise ValueError("Contact number must be exactly 11 digits")
  return value


def strip_required_text(value: object) -> object:
  return value.strip() if isinstance(value, str) else value


def normalize_driver_username(value: str) -> str:
  if not isinstance(value, str):
    raise ValueError("Username must be a string")

  username = value.strip()
  if not username:
    raise ValueError("Username must not be blank")
  if not re.fullmatch(r"[A-Za-z0-9_.]{3,30}", username):
    raise ValueError(
      "Username must be 3 to 30 characters and contain only letters, digits, underscores, or periods"
    )

  return username.lower()


def validate_driver_username(value: str, phone_number: str) -> str:
  username = normalize_driver_username(value)
  if username.isdigit() and username != phone_number:
    raise ValueError("A numeric username must match your phone number")
  return username


def validate_password_strength(value: str) -> str:
  password_pattern = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$")
  if not password_pattern.fullmatch(value):
    raise ValueError(
      "Password must be at least 8 characters and include an uppercase letter, "
      "a lowercase letter, and a number"
    )
  return value
