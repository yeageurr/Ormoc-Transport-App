from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


BorrowRequestStatusFilter = Literal["pending", "approved", "rejected", "cancelled", "ended", "all"]


class BorrowRequestCreate(BaseModel):
  vehicle_id: int = Field(gt=0)


class BorrowRequestDecision(BaseModel):
  owner_message: str | None = Field(default=None, min_length=1, max_length=255)

  @field_validator("owner_message", mode="before")
  @classmethod
  def trim_owner_message(cls, value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class BorrowRequestReject(BaseModel):
  owner_message: str = Field(min_length=1, max_length=255)

  @field_validator("owner_message", mode="before")
  @classmethod
  def trim_owner_message(cls, value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class BorrowRequestReturnConfirmed(BaseModel):
  note: str | None = Field(default=None, min_length=1, max_length=255)

  @field_validator("note", mode="before")
  @classmethod
  def trim_note(cls, value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class BorrowRequestCreated(BaseModel):
  request_id: int
  vehicle_id: int
  status: str
  created_at: datetime


class BorrowRequestCancelled(BaseModel):
  request_id: int
  status: str
  decided_at: datetime


class BorrowRequestDecisionResponse(BaseModel):
  request_id: int
  status: str
  decided_at: datetime


class BorrowRequestReturnResponse(BaseModel):
  request_id: int
  status: Literal["approved"]
  return_requested_at: datetime


class BorrowRequestConfirmReturnResponse(BaseModel):
  request_id: int
  status: Literal["ended"]
  ended_at: datetime
  return_note: str | None


class BorrowRequestVehicle(BaseModel):
  vehicle_id: int
  plate_number: str
  body_color: str
  vehicle_type: str
  pickup_location: str | None


class BorrowRequestOwner(BaseModel):
  name: str
  contact_number: str


class BorrowRequestMineItem(BaseModel):
  request_id: int
  status: str
  created_at: datetime
  decided_at: datetime | None
  owner_message: str | None
  return_requested_at: datetime | None = None
  ended_at: datetime | None = None
  return_note: str | None = None
  vehicle: BorrowRequestVehicle
  owner: BorrowRequestOwner | None


class BorrowRequestBorrower(BaseModel):
  first_name: str
  last_name: str
  contact_number: str
  license_number_masked: str
  license_expiry_date: date


class IncomingBorrowRequestItem(BaseModel):
  request_id: int
  vehicle_id: int
  status: str
  created_at: datetime
  decided_at: datetime | None
  owner_message: str | None
  return_requested_at: datetime | None = None
  ended_at: datetime | None = None
  return_note: str | None = None
  borrower: BorrowRequestBorrower | None


class BorrowRequestMineResponse(BaseModel):
  items: list[BorrowRequestMineItem]
  total: int
  page: int
  limit: int


class IncomingBorrowRequestResponse(BaseModel):
  items: list[IncomingBorrowRequestItem]
  total: int
  page: int
  limit: int
