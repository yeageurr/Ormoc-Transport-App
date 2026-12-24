from collections import deque
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response


REGISTRATION_RATE_LIMIT_ATTEMPTS = 6
REGISTRATION_RATE_LIMIT_WINDOW_SECONDS = 60 * 60
APPLICATION_RESUBMIT_RATE_LIMIT_ATTEMPTS = 6
APPLICATION_RESUBMIT_RATE_LIMIT_WINDOW_SECONDS = 60 * 60
DRIVER_REGISTRATION_PATH = "/auth/register-driver"
DRIVER_REGISTRATION_MULTIPART_PATH = "/auth/register-driver-with-license-photo"
DRIVER_REGISTRATION_PATHS = frozenset(
  {DRIVER_REGISTRATION_PATH, DRIVER_REGISTRATION_MULTIPART_PATH}
)
DRIVER_APPLICATION_RESUBMIT_PATHS = frozenset(
  {
    "/users/me/application/resubmit",
    "/users/me/application/resubmit-with-license-photo",
  }
)

_attempts_by_ip: dict[str, deque[float]] = {}
_resubmit_attempts_by_ip: dict[str, deque[float]] = {}
_attempts_lock = Lock()


def get_client_ip(request: Request) -> str:
  forwarded_for = request.headers.get("x-forwarded-for")
  if forwarded_for is not None:
    # Verify the hosting proxy's X-Forwarded-For behavior at rollout.
    client_ip = forwarded_for.split(",")[-1].strip()
    if client_ip:
      return client_ip
  return request.client.host if request.client else "unknown"


def consume_registration_attempt(client_ip: str, now: float | None = None) -> int | None:
  current_time = monotonic() if now is None else now
  cutoff = current_time - REGISTRATION_RATE_LIMIT_WINDOW_SECONDS
  with _attempts_lock:
    stale_ips = []
    for ip, timestamps in _attempts_by_ip.items():
      while timestamps and timestamps[0] <= cutoff:
        timestamps.popleft()
      if not timestamps:
        stale_ips.append(ip)
    for ip in stale_ips:
      del _attempts_by_ip[ip]

    attempts = _attempts_by_ip.get(client_ip)
    if attempts is not None and len(attempts) >= REGISTRATION_RATE_LIMIT_ATTEMPTS:
      retry_at = attempts[0] + REGISTRATION_RATE_LIMIT_WINDOW_SECONDS
      return max(1, ceil(retry_at - current_time))

    if attempts is None:
      attempts = _attempts_by_ip.setdefault(client_ip, deque())
    attempts.append(current_time)
    return None


def reset_registration_rate_limit_state() -> None:
  with _attempts_lock:
    _attempts_by_ip.clear()
    _resubmit_attempts_by_ip.clear()


def consume_resubmit_attempt(client_ip: str, now: float | None = None) -> int | None:
  current_time = monotonic() if now is None else now
  cutoff = current_time - APPLICATION_RESUBMIT_RATE_LIMIT_WINDOW_SECONDS
  with _attempts_lock:
    stale_ips = []
    for ip, timestamps in _resubmit_attempts_by_ip.items():
      while timestamps and timestamps[0] <= cutoff:
        timestamps.popleft()
      if not timestamps:
        stale_ips.append(ip)
    for ip in stale_ips:
      del _resubmit_attempts_by_ip[ip]

    attempts = _resubmit_attempts_by_ip.get(client_ip)
    if attempts is not None and len(attempts) >= APPLICATION_RESUBMIT_RATE_LIMIT_ATTEMPTS:
      retry_at = attempts[0] + APPLICATION_RESUBMIT_RATE_LIMIT_WINDOW_SECONDS
      return max(1, ceil(retry_at - current_time))
    if attempts is None:
      attempts = _resubmit_attempts_by_ip.setdefault(client_ip, deque())
    attempts.append(current_time)
    return None


class DriverRegistrationRateLimitMiddleware(BaseHTTPMiddleware):
  async def dispatch(
    self,
    request: Request,
    call_next: RequestResponseEndpoint,
  ) -> Response:
    if (
      request.method == "POST"
      and request.url.path.rstrip("/") in DRIVER_REGISTRATION_PATHS
    ):
      retry_after = consume_registration_attempt(get_client_ip(request))
      if retry_after is not None:
        return JSONResponse(
          status_code=429,
          content={
            "error": {
              "code": 429,
              "message": "Too many registration attempts. Try again later.",
              "details": None,
            }
          },
          headers={"Retry-After": str(retry_after)},
        )
    if request.method == "POST" and request.url.path.rstrip("/") in DRIVER_APPLICATION_RESUBMIT_PATHS:
      retry_after = consume_resubmit_attempt(get_client_ip(request))
      if retry_after is not None:
        return JSONResponse(
          status_code=429,
          content={
            "error": {
              "code": 429,
              "message": "Too many application resubmission attempts. Try again later.",
              "details": None,
            }
          },
          headers={"Retry-After": str(retry_after)},
        )
    return await call_next(request)
