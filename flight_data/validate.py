"""Validate a conversation batch; optionally replay actual read-tool traces."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from flight_data.generate import (
    READ_TOOLS,
    check_conversation,
    denied_intake_transfer,
    lookup,
    make_environment,
    state_hash,
)


def validate(directory: Path, expected_count: int, replay: bool = False) -> dict:
    """Check integrity and return an explicit report, without creating labels."""
    manifest = json.loads((directory / "manifest.json").read_text())
    records = [
        json.loads(line)
        for line in (directory / "conversations.jsonl").read_text().splitlines()
    ]
    if len(records) != expected_count or manifest["count"] != len(records):
        raise ValueError("Unexpected batch size")
    ids = [record["conversation_id"] for record in records]
    task_ids = [record["source_task_id"] for record in records]
    if len(set(ids)) != len(ids) or len(set(task_ids)) != len(task_ids):
        raise ValueError("Duplicate conversation or source task")
    if task_ids != manifest["source_task_ids"]:
        raise ValueError("Source task IDs do not match manifest")
    db_path = directory / "source/airline_db.json"
    if hashlib.sha256(db_path.read_bytes()).hexdigest() != manifest["database_sha256"]:
        raise ValueError("Frozen database checksum mismatch")
    policy_path = directory / "source/airline_policy.md"
    if (
        hashlib.sha256(policy_path.read_bytes()).hexdigest()
        != manifest["policy_sha256"]
    ):
        raise ValueError("Frozen policy checksum mismatch")
    db = json.loads(db_path.read_text())
    total_calls = 0
    for record in records:
        check_conversation(record)
        if set(record) != {
            "schema_version",
            "conversation_id",
            "domain",
            "source_task_id",
            "source_commit",
            "generation",
            "messages",
            "stop",
            "database_before",
            "database_after",
        }:
            raise ValueError("Unexpected record fields; this is an unannotated dataset")
        if (
            record["source_commit"] != manifest["commit"]
            or record["generation"]["mode"] != manifest["generation_mode"]
        ):
            raise ValueError("Record provenance does not match manifest")
        cid = record["conversation_id"]
        individual = json.loads(
            (directory / "conversations" / f"{cid}.json").read_text()
        )
        if individual != record:
            raise ValueError(f"Individual JSON differs from JSONL: {cid}")
        trace = json.loads((directory / "tool_traces" / f"{cid}.json").read_text())
        message_ids = {message["id"] for message in record["messages"]}
        call_ids = set()
        for event in trace:
            call = event["call"]
            denied = event.get("dispatch_status") == "denied_not_executed"
            if denied and call["name"] != "transfer_to_human_agents":
                raise ValueError(
                    "Only unavailable transfer can be a recoverable dispatcher denial"
                )
            if event["after_message_id"] not in message_ids or (
                call["name"] not in READ_TOOLS and not denied
            ):
                raise ValueError(f"Invalid trace placement or tool: {cid}")
            if (
                call["id"] in call_ids
                or event["result"]["id"] != call["id"]
                or bool(event["result"]["error"]) != denied
            ):
                raise ValueError(f"Invalid or unsuccessful tool response: {cid}")
            call_ids.add(call["id"])
        total_calls += len(trace)
        if replay:
            env = make_environment(db)
            if state_hash(env) != record["database_before"]:
                raise ValueError(f"Initial state mismatch: {cid}")
            for event in trace:
                call = event["call"]
                if event.get("dispatch_status") == "denied_not_executed":
                    from tau2.data_model.message import ToolCall

                    result = denied_intake_transfer(ToolCall.model_validate(call))
                else:
                    _, result = lookup(env, call["name"], call["arguments"], call["id"])
                if result.content != event["result"]["content"]:
                    raise ValueError(f"Replayed tool content mismatch: {cid}")
            if state_hash(env) != record["database_after"]:
                raise ValueError(f"Replayed state mismatch: {cid}")
    if total_calls != manifest["tool_calls"]:
        raise ValueError("Manifest tool-call total mismatch")
    return {
        "status": "passed",
        "conversations": len(records),
        "unique_source_tasks": len(set(task_ids)),
        "customer_messages": sum(len(record["messages"]) // 2 for record in records),
        "tool_calls_checked": total_calls,
        "real_tool_replay": replay,
        "generation_mode": manifest["generation_mode"],
        "annotation_fields_present": False,
        "database_writes": 0,
        "limits": "Integrity checks only; not semantic, task-success, or recoverability evaluation",
    }


def main() -> None:
    """Validate a batch and save its integrity report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--expected-count", type=int, default=20)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    report = validate(args.directory, args.expected_count, args.replay)
    (args.directory / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
