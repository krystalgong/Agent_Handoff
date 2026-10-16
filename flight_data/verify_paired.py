"""Verify paired experiment inputs and actual model/tool provenance without inference."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from flight_data.generate import PROJECT, digest, make_environment, state_hash
from flight_data.paired import build_note, save, text_content


def normalize(message):
    value = dict(message)
    if "content" in value:
        value["content"] = text_content(value["content"])
    return value


def verify(source: Path, output: Path) -> dict:
    from tau2.data_model.message import (
        AssistantMessage,
        ToolCall,
        ToolMessage,
        UserMessage,
    )
    from tau2.utils.llm_utils import to_litellm_messages

    records = [
        json.loads(line)
        for line in (source / "conversations.jsonl").read_text().splitlines()
    ]
    config = json.loads((output / "run_config.json").read_text())
    assert config["source_sha256"] == digest(records), "Source dataset changed"
    db = json.loads((source / "source/airline_db.json").read_text())
    assert config["db_sha256"] == digest(db)
    checked = []
    for record in records:
        cid = record["conversation_id"]
        note = (output / "handoffs" / f"{cid}.txt").read_text()
        mapping = json.loads((output / "research_maps" / f"{cid}.json").read_text())
        expected_note, expected_map = build_note(
            record,
            json.loads((source / "tool_traces" / f"{cid}.json").read_text()),
            json.loads((source / "annotations" / f"{cid}.json").read_text()),
        )
        assert note == expected_note and mapping == expected_map
        assert not any(
            key in note
            for key in (
                "canonical_item_id",
                "context_message_ids",
                "recoverable",
                "verification_status",
            )
        )
        for condition in config["conditions"]:
            episode = json.loads((output / condition / f"{cid}.json").read_text())
            metrics = episode["metrics"]
            messages = episode["post_cutoff_messages"]
            assert metrics["customer_turns_after_handoff"] == 0
            assert metrics["database_before"] == record["database_after"]
            assert sum(m["role"] == "user" for m in messages) == 1
            logs = [
                json.loads(p.read_text())
                for p in sorted(
                    (output / condition / "model_calls" / cid).glob("*.json")
                )
            ]
            assert len(logs) == metrics["model_calls"]
            request = [
                normalize(m)
                for m in logs[0]["request"]["messages"]
                if m["role"] != "system"
            ]
            if condition == "agent_b_plain_handoff":
                assert messages[0]["content"] == note
                assert request == [{"role": "user", "content": note}]
            else:
                assert messages[0]["content"] == record["messages"][-1]["content"]
                restored = json.loads(
                    (output / "continuation_states" / f"{cid}.json").read_text()
                )["restored_history"]
                models = {
                    "user": UserMessage,
                    "assistant": AssistantMessage,
                    "tool": ToolMessage,
                }
                native = [models[m["role"]].model_validate(m) for m in restored]
                assert request == [normalize(m) for m in to_litellm_messages(native)]
            predicted = [m for m in messages if m["role"] == "assistant"]
            assert len(predicted) == len(logs)
            for response, log in zip(predicted, logs, strict=True):
                raw = log["response"]
                assert text_content(response.get("content")) == text_content(
                    raw.get("content")
                )
                assert response.get("tool_calls") == raw.get("tool_calls")
            env = make_environment(db)
            for message in messages:
                if message["role"] != "assistant":
                    continue
                for call in message.get("tool_calls") or []:
                    actual = env.get_response(ToolCall.model_validate(call))
                    saved = next(
                        m
                        for m in messages
                        if m["role"] == "tool" and m["id"] == call["id"]
                    )
                    assert (
                        actual.content == saved["content"]
                        and actual.error == saved["error"]
                    )
            assert state_hash(env) == metrics["database_after"]
            checked.append(
                {
                    "conversation_id": cid,
                    "condition": condition,
                    "actual_model_calls": len(logs),
                    "status": "passed",
                }
            )
    result = {
        "status": "passed",
        "episodes": len(checked),
        "conversations": len(records),
        "checks": "Exact B text and sidecar regeneration; A history restoration; actual model responses/call IDs; real tool-result and DB replay; no new customer replies.",
        "records": checked,
    }
    save(output / "verification.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset", type=Path, default=PROJECT / "outputs/airline_live_20"
    )
    parser.add_argument(
        "--output", type=Path, default=PROJECT / "outputs/airline_handoff_v2"
    )
    args = parser.parse_args()
    result = verify(args.dataset, args.output)
    print(f"{result['episodes']} episodes: {result['status']}")


if __name__ == "__main__":
    main()
