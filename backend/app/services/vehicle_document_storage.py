"""Private Supabase Storage operations for vehicle registration documents."""

import os
from urllib.parse import quote, urljoin, urlsplit

import requests


STORAGE_TIMEOUT_SECONDS = 10
DEFAULT_VEHICLE_DOCUMENT_BUCKET = "vehicle-documents"


class StorageError(Exception):
  """A storage failure with no provider response, credential, or object path."""

  def __init__(self):
    super().__init__("Document storage is unavailable.")


def _storage_config() -> tuple[str, str, str]:
  supabase_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
  service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
  bucket = os.getenv("SUPABASE_STORAGE_BUCKET", DEFAULT_VEHICLE_DOCUMENT_BUCKET).strip()
  if not supabase_url or not service_key or not bucket:
    raise StorageError()
  return supabase_url, service_key, bucket


def _object_url(supabase_url: str, bucket: str, path: str, *, signed: bool = False) -> str:
  action = "/sign" if signed else ""
  encoded_bucket = quote(bucket, safe="")
  encoded_path = quote(path, safe="/")
  return f"{supabase_url}/storage/v1/object{action}/{encoded_bucket}/{encoded_path}"


def _auth_headers(service_key: str) -> dict[str, str]:
  return {
    "Authorization": f"Bearer {service_key}",
    "apikey": service_key,
  }


def upload_object(path: str, content: bytes, content_type: str) -> None:
  supabase_url, service_key, bucket = _storage_config()
  headers = _auth_headers(service_key)
  headers.update({"Content-Type": content_type, "x-upsert": "false"})
  try:
    response = requests.post(
      _object_url(supabase_url, bucket, path),
      data=content,
      headers=headers,
      timeout=STORAGE_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
  except requests.RequestException:
    raise StorageError() from None


def create_signed_url(path: str, expires_in: int = 300) -> str:
  supabase_url, service_key, bucket = _storage_config()
  try:
    response = requests.post(
      _object_url(supabase_url, bucket, path, signed=True),
      json={"expiresIn": expires_in},
      headers=_auth_headers(service_key),
      timeout=STORAGE_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    payload = response.json()
  except (requests.RequestException, ValueError):
    raise StorageError() from None

  signed_url = payload.get("signedURL") if isinstance(payload, dict) else None
  if not isinstance(signed_url, str) or not signed_url:
    raise StorageError()
  if urlsplit(signed_url).scheme:
    return signed_url
  if signed_url.startswith("/storage/v1/"):
    return urljoin(f"{supabase_url}/", signed_url.lstrip("/"))
  return urljoin(f"{supabase_url}/storage/v1/", signed_url.lstrip("/"))


def delete_object(path: str) -> None:
  supabase_url, service_key, bucket = _storage_config()
  try:
    response = requests.delete(
      _object_url(supabase_url, bucket, path),
      headers=_auth_headers(service_key),
      timeout=STORAGE_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
  except requests.RequestException:
    raise StorageError() from None
