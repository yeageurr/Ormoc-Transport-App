from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import require_role
from app.database import get_db
from app.enums import AccountRole
from app.models.account import Account
from app.schemas.eta_study import EtaStudySummaryResponse
from app.services.eta_study_admin import eta_study_summary


router = APIRouter()


@router.get("/summary", response_model=EtaStudySummaryResponse)
def get_eta_study_summary(
  limit: int = Query(default=50, ge=1, le=200),
  offset: int = Query(default=0, ge=0),
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  return eta_study_summary(db, limit=limit, offset=offset)
