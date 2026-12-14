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
  eta_minutes: float | None


class DashboardIncomingTrip(DashboardOutgoingTrip):
  distance_to_terminal_meters: int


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


class DashboardTripsResponse(BaseModel):
  generated_at: datetime
  incoming_distance_meters: int
  fresh_seconds: int
  outgoing: list[DashboardOutgoingTrip]
  incoming: list[DashboardIncomingTrip]
  recent: list[DashboardRecentTrip]
