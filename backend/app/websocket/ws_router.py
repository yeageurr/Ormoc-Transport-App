from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.core.security import decode_access_token
from app.models.account import Account
from app.models.user import User
from app.enums import AccountRole, AccountStatus
from app.websocket.connection_manager import manager

router = APIRouter()


def _extract_token_from_cookie(websocket: WebSocket) -> str | None:
  # Native clients cannot rely on the browser's httpOnly cookie jar. They
  # authenticate the socket with the same short-lived bearer token used by
  # their REST requests.
  authorization = websocket.headers.get("authorization")
  if authorization and authorization.startswith("Bearer "):
    return authorization.split(" ", 1)[1]

  raw = websocket.cookies.get("access_token")
  if not raw:
    return None
  if raw.startswith("Bearer "):
    return raw.split(" ", 1)[1]
  return raw


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
  """WebSocket clients authenticate via the same `access_token` httpOnly
  cookie the REST client already relies on. Browsers send cookies
  automatically on same-origin WS handshakes, so nothing needs to be
  attached to the URL — this replaces the old `?token=<jwt>` query param,
  which stopped being viable the moment the token moved into an httpOnly
  cookie (client-side JS can no longer read it to build the URL)."""

  token = _extract_token_from_cookie(websocket)
  if token is None:
    await websocket.close(code=4401)  # custom close code, roughly "unauthorized"
    return

  payload = decode_access_token(token)
  if payload is None:
    await websocket.close(code=4401)
    return

  account_id = payload.get("account_id")

  db: Session = SessionLocal()
  try:
    account = db.query(Account).filter(Account.account_id == account_id).first()
    if account is None or account.status != AccountStatus.ACTIVE or account.must_change_password:
      await websocket.close(code=4401)
      return
    if account.role == AccountRole.DRIVER:
      driver = db.query(User).filter(User.account_id == account.account_id).first()
      if driver is None or driver.application_status != "approved":
        reason = "Driver application is not approved"
        await websocket.close(code=1008, reason=reason)
        return
  finally:
    db.close()

  await manager.connect(websocket, account_id)

  try:
    while True:
      # Server -> client channel for targeted notifications and driver queue updates.
      # Still need to receive to detect disconnects properly.
      await websocket.receive_text()
  except WebSocketDisconnect:
    manager.disconnect(account_id)
