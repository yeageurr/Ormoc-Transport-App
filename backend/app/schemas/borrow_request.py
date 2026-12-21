from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


BorrowRequestStatusFilter = Literal["pending", "approved", "rejected", "cancelled", "all"]


class BorrowRequestCreate(BaseModel):
  vehicle_id: int = Field(gt=0)


class BorrowRequestCreated(BaseModel):
  request_id: int
  vehicle_id: int
  status: str
  created_at: datetime


class BorrowRequestCancelled(BaseModel):
  request_id: int
  status: str
  decided_at: datetime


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
  status: str
  created_at: datetime
  decided_at: datetime | None
  owner_message: str | None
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
