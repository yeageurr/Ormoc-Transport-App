from sqlalchemy import DateTime, Integer

from app.database import Base
from app.models import DriverPresence


def test_driver_presence_metadata_has_exact_columns_and_constraints():
  table = Base.metadata.tables["driver_presence"]

  assert set(table.columns.keys()) == {"driver_id", "last_seen_at"}
  assert isinstance(table.c.driver_id.type, Integer)
  assert table.c.driver_id.primary_key is True
  assert table.c.driver_id.autoincrement is False
  driver_foreign_key = next(iter(table.c.driver_id.foreign_keys))
  assert driver_foreign_key.target_fullname == "users.user_id"
  assert isinstance(table.c.last_seen_at.type, DateTime)
  assert table.c.last_seen_at.type.timezone is True
  assert table.c.last_seen_at.nullable is False
  assert table.c.last_seen_at.server_default is not None
  assert table.c.last_seen_at.onupdate is None
  assert DriverPresence.__tablename__ == "driver_presence"
