from inspect import signature

from sqlalchemy.dialects import postgresql

from app.database import get_db
from app.routers.commuter_availability import list_route_availability
from app.services.driver_availability import (
  _build_route_availability_statement,
  get_route_availability_counts,
)


class FakeResult:
  def __init__(self, rows):
    self.rows = rows

  def all(self):
    return self.rows


class FakeSession:
  def __init__(self, rows):
    self.rows = rows
    self.statements = []
    self.commit_count = 0

  def execute(self, statement):
    self.statements.append(statement)
    return FakeResult(self.rows)

  def commit(self):
    self.commit_count += 1


def test_route_availability_returns_all_active_routes_in_route_order_with_zero_counts():
  db = FakeSession([(2, 3), (5, 0), (8, 1)])

  result = get_route_availability_counts(db)

  assert [row.model_dump() for row in result] == [
    {"route_id": 2, "available_count": 3},
    {"route_id": 5, "available_count": 0},
    {"route_id": 8, "available_count": 1},
  ]
  assert len(db.statements) == 1
  assert db.commit_count == 0


def test_route_availability_query_uses_distinct_count_and_outer_join_conditions():
  statement = _build_route_availability_statement()
  sql = " ".join(str(statement.compile(dialect=postgresql.dialect())).lower().split())
  join_and_where = sql.split(" where ", maxsplit=1)
  assert len(join_and_where) == 2
  on_clause = join_and_where[0].split(" on ", maxsplit=1)[1]
  where_clause = join_and_where[1]
  parameters = statement.compile(dialect=postgresql.dialect()).params

  assert "count(distinct(driver_availability_requests.driver_id))" in sql
  assert "left outer join driver_availability_requests" in sql
  assert "driver_availability_requests.status =" in on_clause
  assert parameters["status_1"] == "confirmed"
  assert "driver_availability_requests.expires_at > now()" in on_clause
  assert "driver_availability_requests.status" not in where_clause
  assert "driver_availability_requests.expires_at" not in where_clause
  assert "group by routes.route_id" in sql
  assert "order by routes.route_id" in sql


def test_public_endpoint_has_only_get_db_dependency():
  parameters = signature(list_route_availability).parameters

  assert list(parameters) == ["db"]
  assert parameters["db"].default.dependency is get_db


def test_route_availability_response_contains_counts_only():
  result = list_route_availability(db=FakeSession([(7, 2)]))
  response_item = result[0].model_dump()

  assert list(response_item.keys()) == ["route_id", "available_count"]
  assert response_item == {"route_id": 7, "available_count": 2}
  assert not any(key in response_item for key in ("driver_id", "name", "request_id"))


def test_route_availability_performs_no_writes_or_commit():
  db = FakeSession([(4, 0)])

  get_route_availability_counts(db)

  assert len(db.statements) == 1
  assert db.statements[0].is_select
  assert db.commit_count == 0
