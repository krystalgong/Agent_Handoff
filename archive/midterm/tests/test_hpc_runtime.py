"""Validate staging without GPUs or large ML dependencies."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from flight_data.generate import PROJECT

spec = importlib.util.spec_from_file_location("hpc_runtime", PROJECT / "hpc/runtime.py")
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


def test_archived_packages_import_from_fresh_local_environment(tmp_path):
    base = tmp_path / "shared"
    for folder in ("vllm-env", "harness-env"):
        env = base / folder
        subprocess.run(
            [sys.executable, "-m", "venv", "--without-pip", str(env)], check=True
        )
        site = Path(runtime.inspect_python(env / "bin/python")["site"])
        (site / "airline_runtime_fixture.py").write_text("LOCATION = __file__\n")
    runtime.pack(base)
    target = tmp_path / "node_local"
    runtime.stage(base, target)
    for name in ("serving", "harness"):
        location = subprocess.check_output(
            [
                str(target / name / "bin/python"),
                "-c",
                "import airline_runtime_fixture;print(airline_runtime_fixture.LOCATION)",
            ],
            text=True,
        ).strip()
        assert Path(location).is_relative_to(target)
    with pytest.raises(FileExistsError):
        runtime.stage(base, target)


def test_modified_archive_is_rejected_before_extraction(tmp_path):
    directory = tmp_path / "shared/runtime"
    directory.mkdir(parents=True)
    (directory / "serving-site.tar").write_bytes(b"changed")
    (directory / "manifest.json").write_text(
        json.dumps(
            {
                "environments": {
                    "serving": {
                        "archive": "serving-site.tar",
                        "archive_sha256": "wrong",
                    }
                }
            }
        )
    )
    with pytest.raises(ValueError, match="hash mismatch"):
        runtime.stage(tmp_path / "shared", tmp_path / "node_local")
