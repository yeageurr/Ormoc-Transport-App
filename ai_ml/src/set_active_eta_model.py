"""Select the active ETA registry version (preview-only unless --write is used)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
  sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal  # noqa: E402
from app.models.eta_model_version import EtaModelVersion  # noqa: E402
from app.services.eta_service import resolve_model_path  # noqa: E402


def set_active_eta_model(
  db,
  version_id: int | None = None,
  *,
  deactivate: bool = False,
  write: bool = False,
) -> dict[str, object]:
  if (version_id is not None) == deactivate:
    raise ValueError("Provide exactly one of version_id or deactivate=True")

  if deactivate:
    current = (
      db.query(EtaModelVersion)
      .filter(EtaModelVersion.is_active.is_(True))
      .order_by(EtaModelVersion.version_id.desc())
      .all()
    )
    current_ids = [row.version_id for row in current]
    if write:
      for row in current:
        row.is_active = False
      db.commit()
    else:
      db.rollback()
    return {
      "deactivated_version_ids": current_ids,
      "message": "No ETA model version was active" if not current_ids else "Active ETA models deactivated",
      "write": write,
    }

  version = db.query(EtaModelVersion).filter(EtaModelVersion.version_id == version_id).first()
  if version is None:
    raise ValueError(f"ETA model version {version_id} was not found")
  model_path = resolve_model_path(version.artifact_path)
  if not model_path.is_file():
    raise ValueError(f"ETA model artifact is missing: {model_path}")

  current = (
    db.query(EtaModelVersion)
    .filter(EtaModelVersion.is_active.is_(True))
    .order_by(EtaModelVersion.version_id.desc())
    .all()
  )
  current_ids = [row.version_id for row in current]
  selected_algorithm = version.algorithm
  selected_path = version.artifact_path
  if write:
    for row in current:
      row.is_active = row.version_id == version_id
    version.is_active = True
    db.commit()
  else:
    db.rollback()
  return {
    "version_id": version_id,
    "algorithm": selected_algorithm,
    "artifact_path": selected_path,
    "previous_active_version_ids": current_ids,
    "write": write,
  }


def main() -> None:
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument("version_id", type=int, nargs="?")
  parser.add_argument("--deactivate", action="store_true", help="Deactivate every active ETA model version.")
  action = parser.add_mutually_exclusive_group()
  action.add_argument("--dry-run", action="store_true", help="Preview activation (the default).")
  action.add_argument("--write", action="store_true", help="Make this the active model version.")
  args = parser.parse_args()
  if (args.version_id is not None) == args.deactivate:
    parser.error("provide exactly one of version_id or --deactivate")
  db = SessionLocal()
  try:
    result = set_active_eta_model(db, args.version_id, deactivate=args.deactivate, write=args.write)
    print("Mode: WRITE" if args.write else "Mode: DRY RUN")
    for key, value in result.items():
      if key != "write":
        print(f"{key}: {value}")
  finally:
    db.close()


if __name__ == "__main__":
  main()
