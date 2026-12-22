from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class VehicleListingRequest(BaseModel):
  pickup_location: str = Field(min_length=1, max_length=120)

  @field_validator("pickup_location", mode="before")
  @classmethod
  def strip_pickup_location(cls, value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class VehicleListingResponse(BaseModel):
  vehicle_id: int
  is_listed_for_borrow: bool
  pickup_location: str | None
  cancelled_request_count: int


class VehicleBorrowRoute(BaseModel):
  origin_name: str
  destination_name: str


class VehiclePoolItem(BaseModel):
  vehicle_id: int
  plate_number: str
  body_number: str
  body_color: str
  vehicle_type: str
  condition: str
  pickup_location: str | None
  owner_name: str
  last_trip_route: VehicleBorrowRoute | None


class VehiclePoolResponse(BaseModel):
  items: list[VehiclePoolItem]
  total: int
  page: int
  limit: int


class OwnedVehicleLentOut(BaseModel):
  request_id: int | None
  borrower_name: str
  lent_since: datetime | None
  return_requested_at: datetime | None


class OwnedVehicleItem(BaseModel):
  vehicle_id: int
  plate_number: str
  body_number: str
  vehicle_type: str
  body_color: str
  condition: str
  verification_status: str
  is_listed_for_borrow: bool
  pickup_location: str | None
  last_trip_route: VehicleBorrowRoute | None
  lent_out: OwnedVehicleLentOut | None


class OwnedVehicleResponse(BaseModel):
  vehicle: OwnedVehicleItem | None
