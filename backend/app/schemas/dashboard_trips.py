from datetime import datetime

from pydantic import BaseModel


class DashboardOutgoingTrip(BaseModel):
  trip_id: int
  plate_number: str
  body_number: str
  route_id: int
  origin_terminal_name: str
  destination_name: str
  time_departed: datetime
  elapsed_minutes: float
  overdue: bool
  average_duration_minutes: float | None
  stationary: bool
  eta_minutes: float | None


class DashboardIncomingTrip(DashboardOutgoingTrip):
  distance_to_terminal_meters: int


class DashboardAttentionTrip(DashboardOutgoingTrip):
  distance_to_terminal_meters: int | None


class DashboardRecentTrip(BaseModel):
  trip_id: int
  plate_number: str
  body_number: str
  route_id: int
  origin_terminal_name: str
  destination_name: str
  time_departed: datetime
  time_arrived: datetime | None
  duration_minutes: float | None
  auto_ended: bool


class DashboardRouteCount(BaseModel):
  route_id: int
  outgoing_count: int
  returning_count: int


class DashboardTripsResponse(BaseModel):
  generated_at: datetime
  incoming_distance_meters: int
  fresh_seconds: int
  route_counts: list[DashboardRouteCount]
  outgoing: list[DashboardOutgoingTrip]
  incoming: list[DashboardIncomingTrip]
  attention: list[DashboardAttentionTrip]
  recent: list[DashboardRecentTrip]


class DashboardTripDetailResponse(BaseModel):
  trip_id: int
  status: str
  is_complete: bool
  time_departed: datetime
  time_arrived: datetime | None
  duration_minutes: float | None
  distance_traveled_km: float | None
  average_speed_km: float | None
  auto_ended: bool
  plate_number: str
  body_number: str
  route_id: int
  origin_terminal_name: str
  destination_name: str
  driver_name: str
  driver_code: str
  contact_number: str
  email: str | None
  license_number: str
  license_expiry: datetime
