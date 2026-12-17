import re


def validate_contact_number(value: str | None) -> str | None:
  if value is not None and not re.fullmatch(r"\d{11}", value):
    raise ValueError("Contact number must be exactly 11 digits")
  return value


def validate_password_strength(value: str) -> str:
  password_pattern = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$")
  if not password_pattern.fullmatch(value):
    raise ValueError(
      "Password must be at least 8 characters and include an uppercase letter, "
      "a lowercase letter, and a number"
    )
  return value
