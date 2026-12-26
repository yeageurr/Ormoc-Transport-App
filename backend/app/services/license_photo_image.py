"""Validate and sanitize driver license photos before private storage."""

from io import BytesIO
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError


MAX_LICENSE_PHOTO_BYTES = 5 * 1024 * 1024
MAX_LICENSE_PHOTO_PIXELS = 10_000_000
LICENSE_PHOTO_CONTENT_TYPE = "image/jpeg"


class LicensePhotoInvalid(ValueError):
  """The supplied file is not a supported, decodable license photo."""


class LicensePhotoTooLarge(ValueError):
  """The source or normalized license photo exceeds an allowed limit."""


def normalize_license_photo(content: bytes, *, file_label: str = "License photo") -> bytes:
  """Return a clean JPEG, applying EXIF orientation and flattening alpha white."""
  if len(content) > MAX_LICENSE_PHOTO_BYTES:
    raise LicensePhotoTooLarge(f"{file_label} must be 5 MiB or smaller.")

  try:
    with warnings.catch_warnings():
      warnings.simplefilter("error", Image.DecompressionBombWarning)
      with Image.open(BytesIO(content)) as source:
        # MPO is Pillow's format for multi-picture JPEGs. seek(0) deliberately
        # chooses the first frame and avoids storing an entire burst sequence.
        if source.format not in {"JPEG", "MPO", "PNG"}:
          raise LicensePhotoInvalid(f"{file_label} must be a JPEG or PNG image.")
        source.seek(0)
        width, height = source.size
        if width <= 0 or height <= 0 or width * height > MAX_LICENSE_PHOTO_PIXELS:
          raise LicensePhotoTooLarge(f"{file_label} dimensions are too large.")
        source.load()
        oriented = ImageOps.exif_transpose(source)
        rgba = oriented.convert("RGBA")
        clean = Image.new("RGB", rgba.size, (255, 255, 255))
        clean.paste(rgba, mask=rgba.getchannel("A"))
        output = BytesIO()
        clean.save(output, format="JPEG", quality=90, optimize=True)
  except LicensePhotoInvalid:
    raise
  except LicensePhotoTooLarge:
    raise
  except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
    raise LicensePhotoInvalid(f"{file_label} must be a valid JPEG or PNG image.") from None

  normalized = output.getvalue()
  if len(normalized) > MAX_LICENSE_PHOTO_BYTES:
    raise LicensePhotoTooLarge(f"Processed {file_label.lower()} must be 5 MiB or smaller.")
  return normalized
