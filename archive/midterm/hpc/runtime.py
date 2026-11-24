"""Pack installed packages once; create fresh node-local environments per job.

Do not relocate a virtualenv: recreate it using its original interpreter, then
extract the same package files. Invoke Python modules, never copied CLI scripts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path


def file_hash(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def save(path, data):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(path)


def inspect_python(python):
    code = 'import json,sys,sysconfig;print(json.dumps({"site":sysconfig.get_path("purelib"),"python_version":list(sys.version_info[:3]),"platform":sys.platform}))'
    return json.loads(subprocess.check_output([str(python), "-c", code], text=True))


def pack(base):
    output = base / "runtime"
    output.mkdir(parents=True, exist_ok=True)
    environments = {}
    for name, folder in [("serving", "vllm-env"), ("harness", "harness-env")]:
        python = base / folder / "bin/python"
        info = inspect_python(python)
        site = Path(info["site"])
        target = output / (name + "-site.tar")
        temporary = target.with_suffix(".tar.tmp")
        print("Packing " + name + " packages from " + str(site), flush=True)
        subprocess.run(
            [
                "tar",
                "--exclude=__pycache__",
                "--exclude=*.pyc",
                "-cf",
                str(temporary),
                "-C",
                str(site),
                ".",
            ],
            check=True,
        )
        temporary.replace(target)
        environments[name] = dict(
            info,
            source_python=str(python),
            archive=target.name,
            archive_sha256=file_hash(target),
            archive_bytes=target.stat().st_size,
        )
        print(
            "Packed " + name + ": " + str(target.stat().st_size // 1024**2) + " MiB",
            flush=True,
        )
    save(output / "manifest.json", {"schema_version": 1, "environments": environments})
    print("Runtime archives ready: " + str(output), flush=True)


def stage(base, target):
    directory = base / "runtime"
    manifest = json.loads((directory / "manifest.json").read_text())
    target.mkdir(parents=True, exist_ok=True)
    for name, entry in manifest["environments"].items():
        if name not in {"serving", "harness"}:
            raise ValueError("Unexpected environment name")
        archive = directory / entry["archive"]
        print("Checking " + name + " package archive...", flush=True)
        if file_hash(archive) != entry["archive_sha256"]:
            raise ValueError("Package archive hash mismatch: " + str(archive))
        environment = target / name
        if environment.exists():
            raise FileExistsError("Use a fresh job-local target: " + str(environment))
        subprocess.run(
            [entry["source_python"], "-m", "venv", "--without-pip", str(environment)],
            check=True,
        )
        python = environment / "bin/python"
        info = inspect_python(python)
        if (
            info["python_version"] != entry["python_version"]
            or info["platform"] != entry["platform"]
        ):
            raise ValueError(
                "Local interpreter differs from packed package environment"
            )
        site = Path(info["site"])
        if not site.resolve().is_relative_to(environment.resolve()):
            raise ValueError(
                "Local site-packages did not resolve into fresh environment"
            )
        print("Extracting " + name + " packages to " + str(site), flush=True)
        subprocess.run(["tar", "-xf", str(archive), "-C", str(site)], check=True)
    save(target / "runtime_manifest.json", manifest)
    print("Node-local Python environments ready.", flush=True)


def probe(target):
    """Run before the 72B server: fail with a traceback instead of silent waiting."""
    python = target / "serving/bin/python"
    code = """import faulthandler, pathlib, sys
faulthandler.dump_traceback_later(120, exit=True)
print("Importing node-local PyTorch...", flush=True)
import torch
print("PyTorch:", torch.__version__, torch.__file__, flush=True)
print("Importing node-local vLLM...", flush=True)
import vllm
print("vLLM:", vllm.__version__, vllm.__file__, flush=True)
root = pathlib.Path(sys.prefix).resolve()
assert pathlib.Path(torch.__file__).resolve().is_relative_to(root)
assert pathlib.Path(vllm.__file__).resolve().is_relative_to(root)
faulthandler.cancel_dump_traceback_later()
"""
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    subprocess.run([str(python), "-u", "-c", code], check=True, env=env)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["pack", "stage", "probe"])
    parser.add_argument(
        "--base",
        type=Path,
        default=Path("/scratch/zt1/project/cmsc848n/user")
        / os.environ["USER"]
        / "handoff_72b",
    )
    parser.add_argument("--target", type=Path)
    args = parser.parse_args()
    if args.action == "pack":
        pack(args.base.resolve())
    else:
        if args.target is None:
            parser.error("--target is required for stage/probe")
        if args.action == "stage":
            stage(args.base.resolve(), args.target.resolve())
        else:
            probe(args.target.resolve())


if __name__ == "__main__":
    main()
