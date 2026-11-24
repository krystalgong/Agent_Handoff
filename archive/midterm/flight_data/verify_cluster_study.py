"""No-inference verification of the one-version-per-scenario experiment and ablations."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from flight_data.cluster_client import save, sha
from flight_data.cluster_study import load_dataset
from flight_data.generate import PROJECT, state_hash
from flight_data.item_notes import (
    decode,
    plan_ablations,
    render,
    system_atoms,
    verify_evidence,
)
from flight_data.state_workflow import fresh_case, import_record, native_history


def verify(root):
    from tau2.data_model.message import ToolCall

    db, policy, tasks, meta = load_dataset(root)
    config = json.loads((root / "config.json").read_text())
    checked, positive_paths, active_intakes = [], 0, 0
    controls = []
    for task in tasks:
        cid = task["id"] + "__s" + str(config["seed"])
        raw_path = root / "agent_A/conversations" / f"{cid}.json"
        if not raw_path.exists():
            continue
        raw = json.loads(raw_path.read_text())
        if raw.get("provenance", {}).get("mode") != "live_cluster_regeneration":
            continue
        active_intakes += 1
        assert raw["intake_metrics"]["database_changed"] is False
        if raw["intake_metrics"]["status"] != "cutoff_reached":
            continue  # Failed intakes are retained and reported, not reinterpreted as B outcomes.
        import_record(raw, cid, task, db, allow_dispatcher_denials=True)
        annotation = json.loads(
            (root / "agent_B/annotations" / f"{cid}.json").read_text()
        )
        assert annotation["source_history_sha256"] == sha(raw)
        assert annotation["database_sha256"] == state_hash(fresh_case(db, task))
        assert annotation["annotation_model"] == config["model"]
        customers = {
            f"m{m['idx'] + 1:04d}": m for m in raw["history"] if m["role"] == "user"
        }
        for item in annotation["customer_items"]:
            span = item["source_span"]
            assert (
                customers[item["message_id"]]["content"][span["start"] : span["end"]]
                == span["text"]
            )
        evidence_cache = {}
        for item in annotation["customer_items"] + annotation["system_items"]:
            if item["recoverable"] == 1:
                assert item["recovery_evidence"]
                for evidence in item["recovery_evidence"]:
                    verify_evidence(db, task, evidence, evidence_cache)
                    positive_paths += 1
        expected_system = system_atoms(raw, db, task)
        assert annotation["system_items"] == [
            dict(i, recovery_steps=i["recovery_evidence"]) for i in expected_system
        ]
        full, _ = render(annotation, raw)
        assert (root / "agent_B/handoff" / cid / "full.txt").read_text() == full
        _, payloads = plan_ablations(annotation, raw)
        expected = {"full": (full, []), **payloads}
        for trace_path in sorted((root / "research/traces" / cid).glob("*.json")):
            trace = json.loads(trace_path.read_text())
            row = trace["metrics"]
            assert row["condition"] in expected
            note, omitted = expected[row["condition"]]
            assert row["omitted_group_ids"] == "|".join(omitted)
            assert (root / row["handoff_file"]).read_text() == note
            assert trace["input_sha256"] == sha(
                {
                    "input": note,
                    "seed": row["seed"],
                    "database": sha(task),
                    "model": config["model"],
                }
            )
            assert row["model"] == config["model"]
            assert (
                trace["messages"][0]["role"] == "user"
                and trace["messages"][0]["content"] == note
            )
            assert sum(m["role"] == "user" for m in trace["messages"]) == 1
            env = fresh_case(db, task)
            pending = []
            assert state_hash(env) == trace["database_before_sha256"]
            for message in trace["messages"][1:]:
                if message["role"] == "assistant":
                    saved_result_ids = {
                        m["id"] for m in trace["messages"] if m["role"] == "tool"
                    }
                    for call in message.get("tool_calls") or []:
                        if call["id"] not in saved_result_ids:
                            assert row["error"] is not None, (
                                "Unexecuted call without a recorded runtime error"
                            )
                            continue
                        pending.append(env.get_response(ToolCall.model_validate(call)))
                elif message["role"] == "tool":
                    actual = pending.pop(0)
                    assert actual.id == message["id"]
                    assert actual.error == message["error"] and decode(
                        actual.content
                    ) == decode(message["content"])
                else:
                    raise AssertionError("Unexpected customer reply during B execution")
            assert not pending
            assert state_hash(env) == trace["database_after_sha256"]
            checked.append(
                {"case": cid, "condition": row["condition"], "status": "passed"}
            )
        control_path = root / "research/a_control" / f"{cid}.json"
        if control_path.exists():
            from tau2.utils.llm_utils import to_litellm_messages

            from flight_data.verify_paired import normalize

            control = json.loads(control_path.read_text())
            row = control["metrics"]
            assert (
                row["condition"] == "full_history" and row["model"] == config["model"]
            )
            assert control["input_sha256"] == sha(
                {
                    "input": to_litellm_messages(native_history(raw)),
                    "seed": row["seed"],
                    "database": sha(task),
                    "model": config["model"],
                }
            )
            env = fresh_case(db, task)
            assert state_hash(env) == control["database_before_sha256"]
            if control.get("trace_incomplete"):
                assert row["error"] is not None
                controls.append(
                    {"case": cid, "status": "unverified_control_runtime_error"}
                )
            else:
                logs = [
                    json.loads(f.read_text())
                    for f in sorted(
                        (root / "research/model_calls" / cid / "full_history").glob(
                            "*.json"
                        )
                    )
                ]
                if logs:
                    assert [
                        normalize(m)
                        for m in logs[0]["request"]["messages"]
                        if m["role"] != "system"
                    ] == [
                        normalize(m) for m in to_litellm_messages(native_history(raw))
                    ]
                assert (
                    control["messages"][0]["content"] == raw["history"][-1]["content"]
                )
                assert sum(m["role"] == "user" for m in control["messages"]) == 1
                pending = []
                result_ids = {
                    m["id"] for m in control["messages"] if m["role"] == "tool"
                }
                for message in control["messages"][1:]:
                    if message["role"] == "assistant":
                        for call in message.get("tool_calls") or []:
                            if call["id"] not in result_ids:
                                assert row["error"] is not None
                                continue
                            pending.append(
                                env.get_response(ToolCall.model_validate(call))
                            )
                    elif message["role"] == "tool":
                        actual = pending.pop(0)
                        assert (
                            actual.id == message["id"]
                            and actual.error == message["error"]
                        )
                        assert decode(actual.content) == decode(message["content"])
                    else:
                        raise AssertionError("New customer turn in A execution control")
                assert (
                    not pending and state_hash(env) == control["database_after_sha256"]
                )
                controls.append({"case": cid, "status": "passed"})
    with (root / "agent_B/results.csv").open(newline="") as stream:
        csv_rows = list(csv.DictReader(stream))
    assert len(csv_rows) == len(checked)
    with (root / "agent_A/results.csv").open(newline="") as stream:
        assert len(list(csv.DictReader(stream))) == len(controls)
    result = {
        "status": "passed_available_records"
        if active_intakes
        else "pending_no_regenerated_data",
        "active_regenerated_intakes": active_intakes,
        "expected_scenarios": len(tasks),
        "B_executions_verified": len(checked),
        "A_controls": controls,
        "positive_recovery_paths_verified": positive_paths,
        "records": checked,
        "scope": "Mechanical input, quote, positive retrieval path, single-item plan and actual tool/database replay. Not semantic completeness or complete policy/goal success.",
    }
    save(root / "research/verification.json", result)
    print(json.dumps({k: v for k, v in result.items() if k != "records"}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=PROJECT / "outputs/airline_72b")
    verify(parser.parse_args().dataset)


if __name__ == "__main__":
    main()
