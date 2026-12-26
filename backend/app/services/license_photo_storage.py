"""Private Supabase Storage operations for driver license photos."""

import os
from secrets import token_urlsafe
from urllib.parse import quote, urljoin, urlsplit

import requests


LICENSE_PHOTO_BUCKET = "license-photos"
STORAGE_TIMEOUT_SECONDS = 10


class LicensePhotoStorageError(Exception):
  """A storage failure without provider response or object-path details."""

  def __init__(self):
    super().__init__("License photo storage is unavailable.")


def _storage_config() -> tuple[str, str]:
  supabase_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
  service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
  if not supabase_url or not service_key:
    raise LicensePhotoStorageError()
  return supabase_url, service_key


def _object_url(supabase_url: str, path: str) -> str:
  encoded_path = quote(path, safe="/")
  return f"{supabase_url}/storage/v1/object/{quote(LICENSE_PHOTO_BUCKET, safe='')}/{encoded_path}"


def _headers(service_key: str, *, content_type: str | None = None) -> dict[str, str]:
  headers = {"Authorization": f"Bearer {service_key}", "apikey": service_key}
  if content_type is not None:
    headers.update({"Content-Type": content_type, "x-upsert": "false"})
  return headers


def new_license_photo_path() -> str:
  """Create an opaque path that contains no account or license data."""
  return f"driver-applications/{token_urlsafe(32)}.jpg"


def new_selfie_photo_path() -> str:
  """Create an opaque private path for an applicant selfie."""
  return f"driver-selfies/{token_urlsafe(32)}.jpg"


def upload_license_photo(path: str, content: bytes) -> None:
  supabase_url, service_key = _storage_config()
  try:
    response = requests.post(
      _object_url(supabase_url, path),
      data=content,
      headers=_headers(service_key, content_type="image/jpeg"),
      timeout=STORAGE_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
  except requests.RequestException:
    raise LicensePhotoStorageError() from None


def upload_selfie_photo(path: str, content: bytes) -> None:
  """Upload a normalized selfie JPEG into the private photo bucket."""
  upload_license_photo(path, content)


def delete_selfie_photo(path: str) -> None:
  """Delete a selfie object from the shared private photo bucket."""
  delete_license_photo(path)


def delete_license_photo(path: str) -> None:
  supabase_url, service_key = _storage_config()
  try:
    response = requests.delete(
      _object_url(supabase_url, path),
      headers=_headers(service_key),
      timeout=STORAGE_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
  except requests.RequestException:
    raise LicensePhotoStorageError() from None


def create_license_photo_signed_url(path: str, expires_in: int = 60) -> str:
  supabase_url, service_key = _storage_config()
  encoded_path = quote(path, safe="/")
  try:
    response = requests.post(
      f"{supabase_url}/storage/v1/object/sign/{quote(LICENSE_PHOTO_BUCKET, safe='')}/{encoded_path}",
      json={"expiresIn": expires_in},
      headers=_headers(service_key),
      timeout=STORAGE_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
  except requests.RequestException:
    raise LicensePhotoStorageError() from None
  signed_url = payload.get("signedURL") if isinstance(payload, dict) else None
  if not isinstance(signed_url, str) or not signed_url:
    raise LicensePhotoStorageError()
  if urlsplit(signed_url).scheme:
    return signed_url
  if signed_url.startswith("/storage/v1/"):
    return urljoin(f"{supabase_url}/", signed_url.lstrip("/"))
  return urljoin(f"{supabase_url}/storage/v1/", signed_url.lstrip("/"))


def create_selfie_signed_url(path: str, expires_in: int = 60) -> str:
  """Sign a private selfie object using the shared private photo bucket."""
  return create_license_photo_signed_url(path, expires_in=expires_in)
