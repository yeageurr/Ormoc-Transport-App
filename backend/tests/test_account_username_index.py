import importlib.util
from pathlib import Path

from app.database import Base
from app.models.account import Account


def _load_migration():
  backend_dir = Path(__file__).resolve().parents[1]
  migration_path = (
    backend_dir
    / "alembic"
    / "versions"
    / "c8e6f2a4b0d1_add_case_insensitive_account_username_index.py"
  )
  spec = importlib.util.spec_from_file_location("account_username_index_migration", migration_path)
  migration = importlib.util.module_from_spec(spec)
  assert spec.loader is not None
  spec.loader.exec_module(migration)
  return migration


def test_account_declares_case_insensitive_unique_username_index():
  table = Base.metadata.tables["accounts"]
  index = next(
    index for index in table.indexes
    if index.name == "uq_accounts_username_lower"
  )

  assert Account.__tablename__ == "accounts"
  assert index.unique is True
  assert [str(expression) for expression in index.expressions] == [
    "lower(accounts.username)"
  ]


class FakeResult:
  def __init__(self, count):
    self.count = count

  def scalar_one(self):
    return self.count


class FakeBind:
  def __init__(self, count):
    self.count = count
    self.statement = None

  def execute(self, statement):
    self.statement = statement
    return FakeResult(self.count)


def test_migration_collision_precheck_allows_zero_groups_and_counts_only():
  migration = _load_migration()
  bind = FakeBind(0)

  migration._assert_no_username_collision_groups(bind)

  sql = str(bind.statement).lower()
  assert "select count(*)" in sql
  assert "group by lower(username)" in sql
  assert "having count(*) > 1" in sql


def test_migration_collision_precheck_reports_group_count_without_usernames():
  migration = _load_migration()
  bind = FakeBind(3)

  try:
    migration._assert_no_username_collision_groups(bind)
  except RuntimeError as exc:
    message = str(exc)
  else:
    raise AssertionError("Expected the migration collision pre-check to fail")

  assert "3 case-insensitive username collision group(s)" in message
  assert "username_one" not in message
