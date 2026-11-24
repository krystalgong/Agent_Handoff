"""Offline, audited upgrade from gated intake to independent A/B execution.

Stop the old Slurm job first. Preserve genuine intake and annotation caches;
archive executions from the old prompt/protocol, then resume from the same input.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from flight_data.cluster_client import save
from flight_data.cluster_study import collect_results, experiment_contract
from flight_data.generate import PROJECT


def require_stopped(root):
    path = root / "research/cluster_environment.json"
    if not path.exists():
        return
    job = str(json.loads(path.read_text()).get("slurm_job_id", ""))
    if not job:
        return
    command = shutil.which("squeue")
    if not command:
        raise RuntimeError(
            "Cannot verify recorded Slurm job is stopped; run upgrade on the cluster login node"
        )
    result = subprocess.run(
        [command, "-h", "-j", job, "-o", "%T"], text=True, capture_output=True
    )
    if result.returncode:
        # Slurm can return "Invalid job id" for an already expired job.
        if "Invalid job id" not in result.stderr:
            raise RuntimeError(
                "Could not verify Slurm state; inspect squeue before migration"
            )
    if result.stdout.strip():
        raise RuntimeError(
            "Recorded Slurm job is still active; stop it before uploading/upgrading"
        )


def upgrade(root, archive_root=None):
    import fcntl

    require_stopped(root)
    with (root / "research/.run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return _upgrade_stopped(root, archive_root)


def _upgrade_stopped(root, archive_root=None):
    config = json.loads((root / "config.json").read_text())
    contract_path = root / "research/run_contract.json"
    if not contract_path.exists():
        raise ValueError(
            "No existing run contract; use the new runner normally for a fresh run"
        )
    old = json.loads(contract_path.read_text())
    new = experiment_contract(root, config)
    if old == new:
        print("Independent-branch contract already current; nothing changed.")
        return None
    for key in ("config", "source_hashes", "checkpoint_revision"):
        if old.get(key) != new.get(key):
            raise ValueError("Upgrade refused: experiment input changed: " + key)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    archive = (archive_root or PROJECT.parent / "handoff_archives") / (
        "independent_branches_" + stamp
    )
    archive.mkdir(parents=True, exist_ok=False)
    raw_dir = root / "agent_A/conversations"
    raw_hashes = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in raw_dir.glob("*.json")
    }
    for relative in (
        "research/run_contract.json",
        "research/status.json",
        "research/verification.json",
        "agent_A/results.csv",
        "agent_A/intake.csv",
        "agent_B/results.csv",
    ):
        source = root / relative
        if source.exists():
            target = archive / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    # Preserve old-prompt executions wholesale, never outcome-select them.
    for relative in ("research/traces", "research/a_control"):
        source = root / relative
        if source.exists():
            target = archive / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(target))
    log_root = root / "research/model_calls"
    for case in log_root.iterdir() if log_root.exists() else []:
        if case.is_dir():
            for stage in list(case.iterdir()):
                if stage.name != "intake":
                    target = archive / "research/model_calls" / case.name / stage.name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(stage), str(target))
    # Manual old-protocol execution judgments cannot label new executions.
    review = root / "research/manual_outcomes.csv"
    if review.exists():
        target = archive / "research/manual_outcomes.csv"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(review), str(target))
    with review.open("w", newline="") as stream:
        csv.writer(stream).writerow(
            [
                "conversation_id",
                "condition",
                "validated_task_success",
                "reviewer",
                "evidence",
            ]
        )
    for relative in ("research/status.json", "research/verification.json"):
        source = root / relative
        if source.exists():
            source.unlink()  # Already copied into the archive above.
    assert raw_hashes == {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in raw_dir.glob("*.json")
    }
    # Histories, their inference logs, annotations and extraction calls stay intact.
    save(contract_path, new)
    save(
        root / "research/upgrade_independent_branches.json",
        {
            "archive": str(archive),
            "preserved_raw_history_hashes": raw_hashes,
            "old_contract": old,
            "new_contract": new,
            "why": "Allow B after verified intake dispatcher denials; A is a separate execution control. Shared execution prompt changed, so old executions are archived without selection.",
            "intake_regenerated_by_upgrade": False,
        },
    )
    collect_results(root)
    save(
        root / "research/status.json",
        {
            "phase": "independent_branches_upgrade_complete_resume_needed",
            "preserved_intakes": len(raw_hashes),
            "A_control_episodes": 0,
            "B_episodes": 0,
            "archive": str(archive),
        },
    )
    print(
        "Upgrade complete. Intake histories preserved; old executions archived at "
        + str(archive)
    )
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=PROJECT / "outputs/airline_72b")
    args = parser.parse_args()
    upgrade(args.dataset.resolve())


if __name__ == "__main__":
    main()
