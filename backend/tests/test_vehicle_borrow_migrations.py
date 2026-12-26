import ast
import importlib.util
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory


BACKEND_DIR = Path(__file__).resolve().parents[1]
VERSIONS_DIR = BACKEND_DIR / "alembic" / "versions"
REVISION_A = "b2c4e6f8a0d2"
REVISION_B = "c2d4f6a8b0e1"
REVISION_C = "e9b2c4d6f8a0"


def _load_migration(revision: str):
  matches = list(VERSIONS_DIR.glob(f"{revision}_*.py"))
  assert len(matches) == 1
  spec = importlib.util.spec_from_file_location(f"migration_{revision}", matches[0])
  assert spec is not None and spec.loader is not None
  module = importlib.util.module_from_spec(spec)
  spec.loader.exec_module(module)
  return matches[0], module


def _script_directory() -> ScriptDirectory:
  config = Config()
  config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
  return ScriptDirectory.from_config(config)


def test_vehicle_migrations_chain_after_expected_head_and_leave_one_head():
  migration_a_path, migration_a = _load_migration(REVISION_A)
  migration_b_path, migration_b = _load_migration(REVISION_B)
  migration_c_path, migration_c = _load_migration(REVISION_C)
  assert migration_a.revision == REVISION_A
  assert migration_a.down_revision == "a9d2f4c6b8e1"
  assert migration_b.revision == REVISION_B
  assert migration_b.down_revision == REVISION_A
  assert migration_c.revision == REVISION_C
  assert migration_c.down_revision == REVISION_B

  script = _script_directory()
  assert script.get_revision(REVISION_A).down_revision == "a9d2f4c6b8e1"
  assert script.get_revision(REVISION_B).down_revision == REVISION_A
  assert script.get_revision(REVISION_C).down_revision == REVISION_B
  assert script.get_heads() == [REVISION_C]

  for module in (migration_a, migration_b, migration_c):
    assert callable(module.upgrade)
    assert callable(module.downgrade)
  assert migration_a_path.exists() and migration_b_path.exists() and migration_c_path.exists()


def test_borrower_assignment_guard_is_count_only_and_runs_first():
  migration_path, migration = _load_migration(REVISION_B)
  source = migration_path.read_text()
  assert "SELECT COUNT(*)" in source
  assert "GROUP BY vehicle_id" in source
  assert "HAVING COUNT(*) > 1" in source
  assert "print(" not in source

  class Result:
    def scalar_one(self):
      return 2

  class Bind:
    def __init__(self):
      self.statement = None

    def execute(self, statement):
      self.statement = statement
      return Result()

  bind = Bind()
  with pytest.raises(RuntimeError) as raised:
    migration._assert_no_multiple_vehicle_assignments(bind)
  assert "2 vehicle assignment group(s)" in str(raised.value)
  assert "vehicle_id=101" not in str(raised.value)
  assert "borrower_id=202" not in str(raised.value)
  assert "SELECT COUNT(*)" in str(bind.statement)

  tree = ast.parse(source)
  upgrade = next(
    node for node in tree.body
    if isinstance(node, ast.FunctionDef) and node.name == "upgrade"
  )
  assert isinstance(upgrade.body[0], ast.Assign)
  guard_call = upgrade.body[1]
  assert isinstance(guard_call, ast.Expr)
  assert isinstance(guard_call.value, ast.Call)
  assert isinstance(guard_call.value.func, ast.Name)
  assert guard_call.value.func.id == "_assert_no_multiple_vehicle_assignments"

  backfill_index = source.index("WITH inserted AS (")
  unique_index = source.index('"uq_vehicle_borrower_assignments_vehicle_id"')
  assert source.index("_assert_no_multiple_vehicle_assignments(bind)") < backfill_index
  assert backfill_index < unique_index
  assert "'approved'" in source[backfill_index:unique_index]
  assert "assigned_at, assigned_at" in source[backfill_index:unique_index]
  assert "RETURNING request_id, vehicle_id, borrower_id" in source[backfill_index:unique_index]
  assert "a.vehicle_id = inserted.vehicle_id" in source[backfill_index:unique_index]
  assert "a.borrower_id = inserted.borrower_id" in source[backfill_index:unique_index]


def test_selfie_path_model_and_migration_are_nullable_string_255(monkeypatch):
  from sqlalchemy import String
  from app.models.user import User

  column = User.__table__.c.selfie_photo_path
  assert isinstance(column.type, String)
  assert column.type.length == 255
  assert column.nullable is True

  migration_path, migration = _load_migration(REVISION_C)
  added = []
  dropped = []
  monkeypatch.setattr(migration.op, "add_column", lambda *args: added.append(args))
  monkeypatch.setattr(migration.op, "drop_column", lambda *args: dropped.append(args))
  migration.upgrade()
  migration.downgrade()
  assert added[0][0] == "users"
  assert added[0][1].name == "selfie_photo_path"
  assert isinstance(added[0][1].type, String)
  assert added[0][1].type.length == 255
  assert added[0][1].nullable is True
  assert dropped == [("users", "selfie_photo_path")]
  assert migration_path.exists()
