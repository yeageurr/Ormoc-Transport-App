from typing import Optional
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.security import decode_access_token
from app.models.account import Account
from app.models.user import User
from app.enums import AccountRole, AccountStatus
from app.core.exceptions import DriverApplicationGateError


class OAuth2PasswordBearerWithCookie(OAuth2PasswordBearer):
  async def __call__(self, request: Request) -> Optional[str]:
    # 1. Try reading the token from the HttpOnly cookie first
    token = request.cookies.get("access_token")

    if token:
      # Strip "Bearer " prefix if present in the cookie
      if token.startswith("Bearer "):
        return token.split(" ")[1]
      return token

    # 2. Fall back to checking the Authorization header (via standard OAuth2PasswordBearer)
    return await super().__call__(request)


# Use our custom scheme instead of standard OAuth2PasswordBearer
oauth2_scheme = OAuth2PasswordBearerWithCookie(tokenUrl="auth/login", auto_error=False)


def _resolve_current_account(token: Optional[str], db: Session, allow_password_setup: bool = False) -> Account:
  credentials_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"}
  )

  if not token:
    raise credentials_exception

  payload = decode_access_token(token)
  if payload is None:
    raise credentials_exception

  account_id = payload.get("account_id")
  if account_id is None:
    raise credentials_exception

  account = db.query(Account).filter(Account.account_id == account_id).first()
  if account is None:
    raise credentials_exception

  if account.status != AccountStatus.ACTIVE:
    raise HTTPException(
      status_code=status.HTTP_403_FORBIDDEN,
      detail=f"Account is {account.status.value}"
    )

  if account.must_change_password and not allow_password_setup:
    raise HTTPException(
      status_code=status.HTTP_403_FORBIDDEN,
      detail="Change your temporary password before using this account",
    )

  return account


def get_current_account(token: Optional[str] = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Account:
  return _resolve_current_account(token, db)


def get_account_for_password_setup(token: Optional[str] = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Account:
  """Allow only safe auth setup endpoints to inspect accounts before initial password change."""
  return _resolve_current_account(token, db, allow_password_setup=True)


def require_role(*allowed_roles: AccountRole):
  def role_checker(account: Account = Depends(get_current_account)) -> Account:
    if account.role not in allowed_roles:
      raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to perform this action",
      )
    return account
  role_checker._required_roles = allowed_roles
  return role_checker


def _require_approved_driver_profile(db: Session, account: Account) -> None:
  driver = get_driver_profile(db, account)
  if driver.application_status == "approved":
    return
  if driver.application_status == "pending":
    raise DriverApplicationGateError("application_pending", "Your driver application is pending approval")
  if driver.application_status == "rejected":
    raise DriverApplicationGateError("application_rejected", "Your driver application was rejected")
  raise DriverApplicationGateError(
    "application_not_approved",
    "Your driver application is not approved",
  )


def require_approved_driver(
  account: Account = Depends(require_role(AccountRole.DRIVER)),
  db: Session = Depends(get_db),
) -> Account:
  """Authenticate a driver and require an approved driver profile."""
  _require_approved_driver_profile(db, account)
  return account


def require_approved_account(
  account: Account = Depends(get_current_account),
  db: Session = Depends(get_db),
) -> Account:
  """Preserve non-driver access while gating drivers on application approval."""
  if account.role == AccountRole.DRIVER:
    _require_approved_driver_profile(db, account)
  return account


def require_admin_or_approved_driver(
  account: Account = Depends(require_role(AccountRole.ADMIN, AccountRole.DRIVER)),
  db: Session = Depends(get_db),
) -> Account:
  """Preserve the trip-detail role policy while gating its driver callers."""
  if account.role == AccountRole.DRIVER:
    _require_approved_driver_profile(db, account)
  return account


def get_driver_profile(db: Session, account: Account) -> User:
  """Return the user profile belonging to an authenticated driver account.

  A driver account without its required profile is invalid application data.
  Raise a client-safe error instead of allowing endpoint code to dereference
  ``account.user`` and return a 500.
  """
  driver = db.query(User).filter(User.account_id == account.account_id).first()
  if driver is None:
    raise HTTPException(
      status_code=status.HTTP_403_FORBIDDEN,
      detail="This driver account does not have a driver profile",
    )
  return driver
