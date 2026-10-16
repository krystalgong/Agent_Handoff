"""Verify exported dialogue against actual retained model response logs."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

MARKERS = ("###REQUEST_READY###", "###STOP###", "###TRANSFER###", "###OUT-OF-SCOPE###")


def clean(text: str) -> str:
    for marker in MARKERS:
        text = text.replace(marker, "")
    return text.strip()


def verify_record(record: dict, trace: list[dict], logs: Path) -> dict:
    """Find the accepted contiguous run and reconstruct every visible message."""
    cid = record["conversation_id"]
    attempt = record["generation"]["successful_attempt"]
    directory = logs / "model_calls" / f"{cid}_attempt_{attempt}"
    events = [(p, json.loads(p.read_text())) for p in sorted(directory.glob("*.json"))]
    if not events or not trace:
        raise ValueError("Missing actual inference logs or read trace")
    call_ids = [e["call"]["id"] for e in trace]
    first_tool = next(
        i
        for i, (_, d) in enumerate(events)
        if any(c["id"] == call_ids[0] for c in d["response"].get("tool_calls") or [])
    )
    starts = [
        i
        for i, (p, d) in enumerate(events[: first_tool + 1])
        if "_user_simulator_response_" in p.name
        and clean(d["response"].get("content") or "")
        == record["messages"][1]["content"]
    ]
    if not starts:
        raise ValueError("Cannot locate the actual first customer inference")
    start = starts[-1]
    ends = [
        i
        for i, (p, d) in enumerate(events)
        if i >= first_tool
        and "_user_simulator_response_" in p.name
        and clean(d["response"].get("content") or "")
        == record["messages"][-1]["content"]
    ]
    if not ends:
        raise ValueError("Cannot locate the actual final customer inference")
    end = ends[-1]
    selected = events[start : end + 1]
    rebuilt = [record["messages"][0]]
    emitted_ids, pending = [], []
    for path, data in selected:
        response = data["response"]
        text = response.get("content") or ""
        if "_user_simulator_response_" in path.name:
            role, content = "user", clean(text)
        elif response.get("tool_calls"):
            emitted_ids.extend(c["id"] for c in response["tool_calls"])
            if text:
                pending.append(text)
            continue
        else:
            role, content = "assistant", "\n".join(pending + [text]).strip()
            pending = []
        rebuilt.append(
            {"id": f"m{len(rebuilt) + 1:03d}", "role": role, "content": content}
        )
    if rebuilt != record["messages"] or emitted_ids != call_ids:
        raise ValueError(f"Model logs do not reproduce published dialogue/trace: {cid}")
    return {
        "conversation_id": cid,
        "status": "exact_dialogue_and_call_id_match",
        "fixed_opening_messages": 1,
        "actual_model_calls": len(selected),
        "raw_files": [
            {
                "path": str(p.relative_to(logs)),
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            }
            for p, _ in selected
        ],
    }


def verify_dataset(dataset: Path, logs: Path) -> dict:
    records = [
        json.loads(s)
        for s in (dataset / "conversations.jsonl").read_text().splitlines()
    ]
    rows = [
        verify_record(
            r,
            json.loads(
                (dataset / "tool_traces" / f"{r['conversation_id']}.json").read_text()
            ),
            logs,
        )
        for r in records
    ]
    result = {
        "status": "passed",
        "conversations_verified": len(rows),
        "raw_log_root": str(logs.resolve()),
        "method": "Exact reconstruction from actual local model responses; fixed opening, control-marker removal and preserved tool preambles are explicit.",
        "records": rows,
    }
    (dataset / "llm_provenance.json").write_text(json.dumps(result, indent=2) + "\n")
    return {k: v for k, v in result.items() if k != "records"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify_dataset(args.dataset, args.logs), indent=2))
