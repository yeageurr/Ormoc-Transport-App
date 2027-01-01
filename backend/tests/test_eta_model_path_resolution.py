import os
from pathlib import Path
import shutil
import subprocess
import sys

from app.services.eta_service import BACKEND_ROOT, resolve_model_path


def test_model_path_resolves_from_backend_root_in_repository_layout():
    artifact_path = "app/eta_models/versions/eta_hgbr_v1.joblib"

    resolved = resolve_model_path(artifact_path)

    assert BACKEND_ROOT == Path(__file__).resolve().parents[1]
    assert resolved == BACKEND_ROOT / artifact_path
    assert resolved.is_file()


def test_model_path_resolves_from_copied_app_in_deployment_layout(tmp_path):
    deployment_root = tmp_path / "deployed-backend"
    app_source = Path(__file__).resolve().parents[1] / "app"
    shutil.copytree(app_source, deployment_root / "app")

    artifact_path = Path("app/eta_models/versions/dummy.joblib")
    expected = deployment_root / artifact_path
    expected.parent.mkdir(parents=True, exist_ok=True)
    expected.write_bytes(b"dummy model artifact")

    script = """
from pathlib import Path
import sys

import app.services.eta_service as eta_service

deployment_root = Path(sys.argv[1]).resolve()
module_file = Path(eta_service.__file__).resolve()
resolved = eta_service.resolve_model_path("app/eta_models/versions/dummy.joblib")
expected = deployment_root / "app/eta_models/versions/dummy.joblib"
assert module_file.is_relative_to(deployment_root), (module_file, deployment_root)
assert resolved == expected, (resolved, expected)
assert resolved.is_file()
"""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(deployment_root)
    env["DATABASE_URL"] = "sqlite:///:memory:"

    subprocess.run(
        [sys.executable, "-c", script, str(deployment_root)],
        cwd=deployment_root,
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
