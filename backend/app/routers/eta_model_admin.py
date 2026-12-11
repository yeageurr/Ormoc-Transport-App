from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.permissions import require_role
from app.database import get_db
from app.enums import AccountRole
from app.models.account import Account
from app.services.eta_service import eta_model_status

router = APIRouter()


class EtaModelStatusResponse(BaseModel):
  active_version_id: int | None
  source_in_use: str
  scikit_learn_version: str | None
  joblib_version: str | None
  pandas_version: str | None
  model_file_present: bool
  last_100_prediction_source_counts: dict[str, int]


@router.get("/status", response_model=EtaModelStatusResponse)
def get_eta_model_status(
  db: Session = Depends(get_db),
  admin: Account = Depends(require_role(AccountRole.ADMIN)),
):
  return eta_model_status(db)
