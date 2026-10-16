"""Replay and verify the state-note experiment without making model calls."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from flight_data.generate import PROJECT, digest, state_hash
from flight_data.paired import save, text_content
from flight_data.state_workflow import (
    fresh_case,
    history_input_hash,
    import_record,
    native_history,
    render_state_note,
)
from flight_data.verify_paired import normalize


def verify(dataset: Path, require_complete=True):
    from tau2.data_model.message import ToolCall
    from tau2.utils.llm_utils import to_litellm_messages

    config = json.loads((dataset / "_research/run_config.json").read_text())
    research = dataset / "_research/source"
    for name, expected in config["source_snapshot_sha256"].items():
        assert hashlib.sha256((research / name).read_bytes()).hexdigest() == expected
    db = json.loads((research / "airline_db.json").read_text())
    tasks = {
        t["id"]: t for t in json.loads((research / "variant_tasks.json").read_text())
    }
    checked = []
    items_total = positive_total = 0
    pending = []
    for filename, expected in config["source_files"].items():
        cid = Path(filename).stem
        paths = [
            dataset / condition / "results" / filename
            for condition in ["agent_A", "agent_B"]
        ]
        if not all(p.exists() for p in paths):
            pending.append(cid)
            if require_complete:
                raise ValueError(f"Unfinished case: {cid}")
            continue
        for condition in ["agent_A", "agent_B"]:
            assert (
                hashlib.sha256(
                    (dataset / condition / "conversations" / filename).read_bytes()
                ).hexdigest()
                == expected
            )
        raw = json.loads((dataset / "agent_B/conversations" / filename).read_text())
        record, native = import_record(raw, cid, tasks[raw["task_id"]], db)
        annotation = json.loads(
            (dataset / "agent_B/annotations" / filename).read_text()
        )
        assert annotation["source_record_sha256"] == digest(record)
        source_by_id = {m["id"]: m for m in record["messages"]}
        for item in annotation["items"]:
            message = source_by_id[item["message_id"]]
            span = item["source_span"]
            assert message["role"] == "user"
            assert message["content"][span["start"] : span["end"]] == span["text"]
            signature = digest(
                [item["message_id"], span["start"], span["text"], item["kind"]]
            )[:12]
            assert item["item_id"] == f"{cid}.{item['message_id']}.{signature}"
            items_total += 1
            if item["recoverable"] == 1:
                positive_total += 1
                assert item["recovery_evidence"]
                env = fresh_case(db, tasks[raw["task_id"]])
                for e in item["recovery_evidence"]:
                    response = env.get_response(
                        ToolCall(
                            id="verify",
                            name=e["tool"],
                            arguments=e["arguments"],
                            requestor="assistant",
                        )
                    )
                    assert not response.error
                    try:
                        value = json.loads(response.content)
                    except ValueError:
                        value = response.content
                    field = e["field_path"]
                    if field not in ("", "$"):
                        for part in field.split("."):
                            value = (
                                value[int(part)]
                                if isinstance(value, list)
                                else value[part]
                            )
                    assert value == e["recovered_value"]
        note, mapping = render_state_note(record, raw, annotation)
        folder = dataset / "agent_B/handoff" / cid
        assert (folder / "full.txt").read_text() == note
        assert json.loads((folder / "research_map.json").read_text()) == mapping
        for segment in mapping["segments"]:
            assert set(segment["source_message_ids"]) <= set(source_by_id)
            assert note[segment["start"] : segment["end"]]
        assert note.count("Final customer message — verbatim:") == 1
        assert note.endswith(record["messages"][-1]["content"] + "\n\n")
        assert not any(i["item_id"] in note for i in annotation["items"])
        assert not any(
            key in note
            for key in (
                "label_key",
                "recoverable_from_db",
                "source_message_ids",
                "fact_id",
                "source_span",
            )
        )
        for condition, path in zip(["agent_A", "agent_B"], paths, strict=True):
            episode = json.loads(path.read_text())
            m = episode["metrics"]
            messages = episode["messages"]
            assert (
                m["customer_turns_after_handoff"] == 0
                and m["customer_present"] is False
            )
            assert m["database_before"] == record["database_after"]
            assert sum(x["role"] == "user" for x in messages) == 1
            logs = [
                json.loads(p.read_text())
                for p in sorted(
                    (dataset / condition / "results/model_calls" / cid).glob("*.json")
                )
            ]
            assert len(logs) == m["model_calls"]
            first = [
                normalize(msg)
                for msg in logs[0]["request"]["messages"]
                if msg["role"] != "system"
            ]
            expected_input = (
                history_input_hash(raw)
                if condition == "agent_A"
                else hashlib.sha256(note.encode()).hexdigest()
            )
            assert episode["input_sha256"] == expected_input
            if condition == "agent_B":
                assert messages[0]["content"] == note
                assert first == [{"role": "user", "content": note}]
            else:
                assert messages[0]["content"] == record["messages"][-1]["content"]
                assert first == [
                    normalize(msg) for msg in to_litellm_messages(native_history(raw))
                ]
            assistants = [x for x in messages if x["role"] == "assistant"]
            assert len(assistants) == len(logs)
            for response, log in zip(assistants, logs, strict=True):
                assert text_content(response.get("content")) == text_content(
                    log["response"].get("content")
                )
                assert response.get("tool_calls") == log["response"].get("tool_calls")
            env = fresh_case(db, tasks[raw["task_id"]])
            for message in messages:
                if message["role"] != "assistant":
                    continue
                for call in message.get("tool_calls") or []:
                    result = env.get_response(ToolCall.model_validate(call))
                    saved = next(
                        x
                        for x in messages
                        if x["role"] == "tool" and x["id"] == call["id"]
                    )
                    assert (
                        result.content == saved["content"]
                        and result.error == saved["error"]
                    )
            assert state_hash(env) == m["database_after"]
            checked.append(
                {
                    "case": cid,
                    "condition": condition,
                    "model_calls": len(logs),
                    "status": "passed",
                }
            )
    result = {
        "status": "passed" if not pending else "partial",
        "episodes": len(checked),
        "cases": len(checked) // 2,
        "pending_cases": pending,
        "annotation_items_checked": items_total,
        "positive_recovery_paths_checked": positive_total,
        "records": checked,
        "scope": "Raw import hashes, F/U prefix replay, customer quote anchors/IDs, positive DB paths, exact state notes and B-only input, restored A history, actual model responses/call IDs, tool/database replay. Semantic correctness and completeness require human review.",
    }
    save(dataset / "verification.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=PROJECT / "outputs/airline_72b")
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    result = verify(args.dataset, not args.allow_partial)
    print(
        f"{result['episodes']} episodes / {result['cases']} cases: {result['status']}"
    )


if __name__ == "__main__":
    main()
