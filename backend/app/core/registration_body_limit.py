"""Streaming request-size cap for public multipart driver registration."""

import json


MAX_REGISTRATION_REQUEST_BYTES = 12 * 1024 * 1024
MULTIPART_DRIVER_REGISTRATION_PATH = "/auth/register-driver-with-license-photo"
MULTIPART_DRIVER_APPLICATION_RESUBMIT_PATH = "/users/me/application/resubmit-with-license-photo"


def _too_large_body() -> bytes:
  return json.dumps(
    {
      "error": {
        "code": 413,
        "message": "Registration request is too large.",
        "details": None,
      }
    }
  ).encode("utf-8")


class RegistrationBodyLimitMiddleware:
  """Reject oversized multipart bodies without accumulating them in memory."""

  def __init__(self, app):
    self.app = app

  async def __call__(self, scope, receive, send):
    if (
      scope["type"] != "http"
      or scope.get("method") != "POST"
      or scope.get("path", "").rstrip("/") not in {
        MULTIPART_DRIVER_REGISTRATION_PATH,
        MULTIPART_DRIVER_APPLICATION_RESUBMIT_PATH,
      }
    ):
      await self.app(scope, receive, send)
      return

    headers = {key.lower(): value for key, value in scope.get("headers", [])}
    content_length = headers.get(b"content-length")
    if content_length is not None:
      try:
        declared_size = int(content_length)
      except ValueError:
        declared_size = MAX_REGISTRATION_REQUEST_BYTES + 1
      if declared_size > MAX_REGISTRATION_REQUEST_BYTES:
        await self._send_too_large(send)
        return

    received = 0
    response_started = False

    async def limited_receive():
      nonlocal received
      message = await receive()
      if message["type"] == "http.request":
        received += len(message.get("body", b""))
        if received > MAX_REGISTRATION_REQUEST_BYTES:
          raise _RegistrationRequestTooLarge()
      return message

    async def tracked_send(message):
      nonlocal response_started
      if message["type"] == "http.response.start":
        response_started = True
      await send(message)

    try:
      await self.app(scope, limited_receive, tracked_send)
    except _RegistrationRequestTooLarge:
      if not response_started:
        await self._send_too_large(send)

  @staticmethod
  async def _send_too_large(send):
    body = _too_large_body()
    await send(
      {
        "type": "http.response.start",
        "status": 413,
        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
      }
    )
    await send({"type": "http.response.body", "body": body})


class _RegistrationRequestTooLarge(Exception):
  pass
