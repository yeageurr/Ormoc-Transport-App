import asyncio
from datetime import datetime, timedelta, timezone
from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from PIL import Image
from starlette.datastructures import UploadFile

from app.core.registration_body_limit import (
  MAX_REGISTRATION_REQUEST_BYTES,
  MULTIPART_DRIVER_APPLICATION_RESUBMIT_PATH,
  MULTIPART_DRIVER_REGISTRATION_PATH,
  RegistrationBodyLimitMiddleware,
)
from app.routers import auth
from app.schemas.auth import DriverRegistrationRequest
from app.services import license_photo_image
from app.services import license_photo_storage


def _jpeg_with_orientation(orientation: int = 6) -> bytes:
  image = Image.new("RGB", (2, 3), (240, 10, 20))
  exif = Image.Exif()
  exif[274] = orientation
  exif[270] = "private location metadata"
  output = BytesIO()
  image.save(output, format="JPEG", exif=exif)
  return output.getvalue()


def _transparent_png() -> bytes:
  image = Image.new("RGBA", (2, 2), (255, 0, 0, 0))
  image.putpixel((0, 0), (0, 0, 255, 255))
  output = BytesIO()
  image.save(output, format="PNG")
  return output.getvalue()


def _payload() -> DriverRegistrationRequest:
  return DriverRegistrationRequest(
    first_name="Sample",
    last_name="Driver",
    contact_number="09123456789",
    username="sample.driver",
    email="sample@example.com",
    license_num="ABC1234567890",
    license_expiry=datetime.now(timezone.utc) + timedelta(days=10),
    password="StrongPass1",
  )


def _upload(content: bytes, filename="license.png", content_type="image/png"):
  return UploadFile(
    filename=filename,
    file=BytesIO(content),
    headers={"content-type": content_type},
  )


def _call_multipart_route(photo=None, selfie=None):
  payload = _payload()
  return auth.register_driver_account_with_license_photo(
    first_name=payload.first_name,
    last_name=payload.last_name,
    contact_number=payload.contact_number,
    license_num=payload.license_num,
    license_expiry=payload.license_expiry,
    password=payload.password,
    username=payload.username,
    email=str(payload.email) if payload.email is not None else None,
    license_photo=photo,
    selfie=selfie,
    db=object(),
  )


def test_normalizer_rotates_exif_orientation_drops_metadata_and_outputs_jpeg():
  normalized = license_photo_image.normalize_license_photo(_jpeg_with_orientation())
  with Image.open(BytesIO(normalized)) as image:
    assert image.format == "JPEG"
    assert image.size == (3, 2)
    assert image.getexif() == {}
    assert not image.info.get("exif")


def test_normalizer_flattens_transparent_png_onto_white_and_outputs_jpeg():
  normalized = license_photo_image.normalize_license_photo(_transparent_png())
  with Image.open(BytesIO(normalized)) as image:
    assert image.format == "JPEG"
    assert image.mode == "RGB"
    assert image.getpixel((1, 1))[0] > 240
    assert image.getpixel((1, 1))[1] > 240
    assert image.getpixel((1, 1))[2] > 240


def test_normalizer_accepts_first_frame_of_mpo(monkeypatch):
  original_open = license_photo_image.Image.open
  original_exif_transpose = license_photo_image.ImageOps.exif_transpose
  seen = {"first_frame": False}

  class FirstFrameMpo:
    format = "MPO"
    size = (2, 2)
    info = {}

    def __enter__(self):
      return self

    def __exit__(self, *_args):
      return False

    def seek(self, index):
      assert index == 0
      seen["first_frame"] = True

    def load(self):
      return None

    def convert(self, mode):
      return Image.new(mode, self.size, "white")

  monkeypatch.setattr(license_photo_image.Image, "open", lambda *_args, **_kwargs: FirstFrameMpo())
  monkeypatch.setattr(license_photo_image.ImageOps, "exif_transpose", lambda image: image)
  try:
    normalized = license_photo_image.normalize_license_photo(b"MPO test bytes")
  finally:
    monkeypatch.setattr(license_photo_image.Image, "open", original_open)
    monkeypatch.setattr(license_photo_image.ImageOps, "exif_transpose", original_exif_transpose)
  assert seen["first_frame"]
  with Image.open(BytesIO(normalized)) as image:
    assert image.format == "JPEG"


def test_normalizer_enforces_output_size_and_10_megapixel_limit(monkeypatch):
  original_bytes_io = license_photo_image.BytesIO
  calls = {"count": 0}

  class OversizedOutput(BytesIO):
    def getvalue(self):
      return b"x" * (license_photo_image.MAX_LICENSE_PHOTO_BYTES + 1)

  def oversized_output_factory(content=b""):
    calls["count"] += 1
    return original_bytes_io(content) if calls["count"] == 1 else OversizedOutput()

  monkeypatch.setattr(license_photo_image, "BytesIO", oversized_output_factory)
  with pytest.raises(license_photo_image.LicensePhotoTooLarge, match="Processed"):
    license_photo_image.normalize_license_photo(_transparent_png())
  monkeypatch.setattr(license_photo_image, "BytesIO", original_bytes_io)

  class HugeImage:
    format = "JPEG"
    size = (10_000, 5_001)

    def __enter__(self):
      return self

    def __exit__(self, *_args):
      return False

    def seek(self, _index):
      return None

  monkeypatch.setattr(license_photo_image.Image, "open", lambda *_args, **_kwargs: HugeImage())
  with pytest.raises(license_photo_image.LicensePhotoTooLarge, match="dimensions"):
    license_photo_image.normalize_license_photo(b"valid enough header")


@pytest.mark.parametrize(
  "dimensions,should_reject",
  [((3162, 3162), False), ((3163, 3163), True)],
)
def test_normalizer_pixel_limit_just_below_and_above(dimensions, should_reject, monkeypatch):
  class PixelImage:
    format = "JPEG"
    size = dimensions

    def __enter__(self):
      return self

    def __exit__(self, *_args):
      return False

    def seek(self, _index):
      return None

    def load(self):
      return None

    def convert(self, mode):
      return Image.new(mode, (1, 1), "white")

  monkeypatch.setattr(license_photo_image.Image, "open", lambda *_args, **_kwargs: PixelImage())
  monkeypatch.setattr(license_photo_image.ImageOps, "exif_transpose", lambda image: image)
  if should_reject:
    with pytest.raises(license_photo_image.LicensePhotoTooLarge, match="dimensions"):
      license_photo_image.normalize_license_photo(b"tiny")
  else:
    assert license_photo_image.normalize_license_photo(b"tiny").startswith(b"\xff\xd8")


def test_storage_targets_private_license_bucket_with_fake_http(monkeypatch):
  calls = []
  monkeypatch.setenv("SUPABASE_URL", "https://storage.example.invalid")
  monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "fake-test-key")

  class FakeResponse:
    def raise_for_status(self):
      return None

  monkeypatch.setattr(
    license_photo_storage.requests,
    "post",
    lambda url, **kwargs: calls.append((url, kwargs)) or FakeResponse(),
  )
  license_photo_storage.upload_license_photo("driver-applications/opaque.jpg", b"jpeg")

  assert len(calls) == 1
  url, options = calls[0]
  assert "/license-photos/driver-applications/opaque.jpg" in url
  assert options["headers"]["Content-Type"] == "image/jpeg"
  assert options["headers"]["x-upsert"] == "false"
  assert options["timeout"] == license_photo_storage.STORAGE_TIMEOUT_SECONDS


def test_multipart_route_is_public_optional_photo_and_preserves_response_shape(monkeypatch):
  calls = []

  def register_call(db, payload, license_photo=None, selfie=None):
    calls.append((db, payload, license_photo, selfie))
    return SimpleNamespace(driver_id="D00001", application_status="pending")

  monkeypatch.setattr(auth, "register_driver", register_call)
  app = FastAPI()
  app.include_router(auth.router, prefix="/auth")
  schema = app.openapi()["paths"][MULTIPART_DRIVER_REGISTRATION_PATH]["post"]
  request_schema = schema["requestBody"]["content"]
  assert set(request_schema) == {"multipart/form-data"}
  assert "security" not in schema
  ref = request_schema["multipart/form-data"]["schema"]["$ref"].split("/")[-1]
  body_fields = app.openapi()["components"]["schemas"][ref]
  assert set(body_fields["properties"]) == {
    "first_name", "last_name", "contact_number", "license_num", "license_expiry",
    "password", "username", "email", "license_photo", "selfie",
  }
  assert "license_photo" not in body_fields["required"]
  assert _call_multipart_route(_upload(_transparent_png())).model_dump() == {
    "driver_id": "D00001", "application_status": "pending"
  }
  assert calls[0][1].first_name == "Sample"
  assert calls[0][2].startswith(b"\xff\xd8")
  assert len(calls[0][2]) <= license_photo_image.MAX_LICENSE_PHOTO_BYTES
  assert calls[0][3] is None

  calls.clear()
  _call_multipart_route(None, _upload(_transparent_png(), "selfie.png"))
  assert calls[0][2] is None
  assert calls[0][3].startswith(b"\xff\xd8")

  calls.clear()
  _call_multipart_route(None)
  assert len(calls) == 1
  assert calls[0][2] is None
  assert calls[0][3] is None


def test_invalid_and_oversized_photos_never_call_registration(monkeypatch):
  calls = []
  monkeypatch.setattr(auth, "register_driver", lambda *args, **kwargs: calls.append(args))

  with pytest.raises(HTTPException) as invalid:
    _call_multipart_route(_upload(b"GIF89a-not-an-image", "photo.gif", "image/gif"))
  assert invalid.value.status_code == 422
  assert "JPEG or PNG" in invalid.value.detail

  with pytest.raises(HTTPException) as oversized:
    _call_multipart_route(
      _upload(b"x" * (license_photo_image.MAX_LICENSE_PHOTO_BYTES + 1), "photo.jpg", "image/jpeg")
    )
  assert oversized.value.status_code == 413
  assert calls == []


def test_upload_validation_names_the_file_that_failed(monkeypatch):
  monkeypatch.setattr(auth, "register_driver", lambda *args, **kwargs: None)
  with pytest.raises(HTTPException) as license_error:
    _call_multipart_route(_upload(b"bad license"), _upload(_transparent_png(), "selfie.png"))
  assert license_error.value.status_code == 422
  assert "License photo" in license_error.value.detail
  with pytest.raises(HTTPException) as selfie_error:
    _call_multipart_route(_upload(_transparent_png()), _upload(b"bad selfie", "selfie.png"))
  assert selfie_error.value.status_code == 422
  assert "Selfie" in selfie_error.value.detail


def test_selfie_over_5_mib_returns_413_with_file_name(monkeypatch):
  monkeypatch.setattr(auth, "register_driver", lambda *args, **kwargs: None)
  with pytest.raises(HTTPException) as caught:
    _call_multipart_route(None, _upload(b"x" * (license_photo_image.MAX_LICENSE_PHOTO_BYTES + 1), "selfie.jpg"))
  assert caught.value.status_code == 413
  assert "Selfie" in caught.value.detail


@pytest.mark.parametrize(
  "path",
  [MULTIPART_DRIVER_REGISTRATION_PATH, MULTIPART_DRIVER_APPLICATION_RESUBMIT_PATH],
)
def test_request_cap_rejects_stream_without_content_length_before_body_finishes(path):
  total_chunks = 16
  state = {"received": 0, "completed": False}
  sent = []

  class ReaderApp:
    async def __call__(self, scope, receive, send):
      while True:
        message = await receive()
        if message["type"] == "http.request" and not message.get("more_body", False):
          state["completed"] = True
          break

  middleware = RegistrationBodyLimitMiddleware(ReaderApp())
  scope = {
    "type": "http",
    "method": "POST",
    "path": f"{path}/",
    "headers": [(b"content-type", b"multipart/form-data; boundary=test")],
  }

  async def receive():
    state["received"] += 1
    return {
      "type": "http.request",
      "body": b"x" * 1024 * 1024,
      "more_body": state["received"] < total_chunks,
    }

  async def send(message):
    sent.append(message)

  asyncio.run(middleware(scope, receive, send))
  assert MAX_REGISTRATION_REQUEST_BYTES == 12 * 1024 * 1024
  assert state["received"] == 13
  assert not state["completed"]
  assert sent[0]["status"] == 413
  assert b"Registration request is too large." in sent[1]["body"]
