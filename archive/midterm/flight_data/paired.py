"""Paired customer-absent continuation and plain-note handoff experiments.

Research identifiers and annotations are written only to sidecars, never B input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from flight_data.generate import PROJECT, digest, make_environment, state_hash
from flight_data.receiver import run_receiver, score_reference


def save(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def text_content(value) -> str:
    return "\n".join(value) if isinstance(value, list) else value or ""


def readable(value, indent=0) -> str:
    """Render every tool-result value without research or transport metadata."""
    pad = " " * indent
    if isinstance(value, (dict, list)) and not value:
        return pad + json.dumps(value)
    if isinstance(value, dict):
        lines = []
        for key, item in value.items():
            label = key.replace("_", " ").capitalize()
            if isinstance(item, (dict, list)) and item:
                lines.append(f"{pad}{label}:\n{readable(item, indent + 2)}")
            else:
                lines.append(f"{pad}{label}: {json.dumps(item, ensure_ascii=False)}")
        return "\n".join(lines)
    if isinstance(value, list):
        return "\n".join(
            f"{pad}Entry {i + 1}:\n{readable(v, indent + 2)}"
            for i, v in enumerate(value)
        )
    return pad + json.dumps(value, ensure_ascii=False)


def build_note(record: dict, trace: list, annotation: dict) -> tuple[str, dict]:
    """Lossless visible dialogue plus complete lookup results, each rendered once, with a short lookup-derived overview.

    No model summarization: errors, contradictions and missing consent survive.
    Source-message IDs, item types, spans and labels remain outside the note.
    """
    note = (
        "AIRLINE CASE HANDOFF\n"
        "Customer, reservation, flight and request details follow in intake order. "
        "Customer statements are quoted verbatim. Lookup details are system records; "
        "Agent A statements may contain mistakes. No booking changes were made. "
        "The final customer statement is the cutoff; no customer is available now.\n\n"
    )
    segments = []
    item_by_message = {
        m["message_id"]: m["items"] for m in annotation["customer_messages"]
    }

    def append(title, body, source):
        nonlocal note
        note += title + ":\n"
        start = len(note)
        note += body
        end = len(note)
        note += "\n\n"
        segment = {
            "segment_id": f"{record['conversation_id']}_s{len(segments) + 1:03d}",
            "start": start,
            "end": end,
            **source,
        }
        segments.append(segment)
        return segment

    names, accounts, reservations, flights = set(), set(), set(), set()
    overview_sources = []
    for n, event in enumerate(trace):
        if event["dispatch_status"] != "executed_read":
            continue
        try:
            data = json.loads(event["result"]["content"])
        except (ValueError, TypeError):
            continue
        if not isinstance(data, dict):
            continue
        if event["call"]["name"] == "get_user_details" and data.get("name"):
            name = data["name"]
            names.add(
                " ".join(str(v) for v in name.values())
                if isinstance(name, dict)
                else str(name)
            )
        if data.get("user_id"):
            accounts.add(data["user_id"])
        if data.get("reservation_id"):
            reservations.add(data["reservation_id"])
        for flight in data.get("flights", []):
            if isinstance(flight, dict) and flight.get("flight_number"):
                flights.add(
                    f"{flight['flight_number']} ({flight.get('origin', '?')} to {flight.get('destination', '?')}, {flight.get('date', '?')})"
                )
        overview_sources.append(n)
    append(
        "Customer and flight overview",
        "\n".join(
            [
                "Customer name: "
                + (
                    "; ".join(sorted(names))
                    or "Not verified by an intake profile lookup; do not infer from account ID or passenger name."
                ),
                "Customer account: "
                + (
                    "; ".join(sorted(accounts))
                    or "See customer statements below; not verified by lookup."
                ),
                "Reservation: "
                + (
                    "; ".join(sorted(reservations))
                    or "No reservation details retrieved during intake."
                ),
                "Flight: "
                + (
                    "; ".join(sorted(flights))
                    or "No booked-flight details retrieved during intake."
                ),
                "Request and conditions: The customer statements below, ending with the final request, are authoritative. Preserve all conditions; do not infer consent.",
            ]
        ),
        {
            "source_message_ids": sorted(
                {trace[n]["after_message_id"] for n in overview_sources}
            ),
            "source_role": "tool",
            "source_kind": "case_overview",
            "source_trace_indices": overview_sources,
            "ablation_note": "Overview repeats lookup facts; remove matching overview content too in a future semantic ablation.",
        },
    )

    for i, message in enumerate(record["messages"]):
        title = (
            "Final customer request"
            if i == len(record["messages"]) - 1
            else "Customer statement"
            if message["role"] == "user"
            else "Agent A statement"
        )
        append(
            title,
            message["content"],
            {
                "source_message_ids": [message["id"]],
                "source_role": message["role"],
                "source_kind": "dialogue",
                "items": item_by_message.get(message["id"], []),
            },
        )
        for n, event in enumerate(trace):
            if event["after_message_id"] != message["id"]:
                continue
            raw = event["result"]["content"]
            try:
                result = readable(json.loads(raw))
            except (ValueError, TypeError):
                result = raw
            body = (
                "Lookup or attempted action: "
                + event["call"]["name"].replace("_", " ")
                + "\nInputs:\n"
                + readable(event["call"]["arguments"])
                + "\nResult:\n"
                + result
            )
            append(
                "System lookup details"
                if event["dispatch_status"] == "executed_read"
                else "Intake action denied (not executed)",
                body,
                {
                    "source_message_ids": [message["id"]],
                    "source_role": "tool",
                    "source_kind": "tool_result",
                    "source_trace_index": n,
                    "source_tool_call_id": event["call"]["id"],
                },
            )
    for segment in segments:
        mapped = []
        for item in segment.pop("items", []):
            mapped.append(
                {
                    **item,
                    "note_spans": [
                        {
                            "start": segment["start"] + span["start"],
                            "end": segment["start"] + span["end"],
                            "text": span["text"],
                        }
                        for span in item["spans"]
                    ],
                }
            )
        segment["information_items"] = mapped
        for item in mapped:
            for span in item["note_spans"]:
                assert note[span["start"] : span["end"]] == span["text"]
    return note, {
        "schema_version": "2.0",
        "conversation_id": record["conversation_id"],
        "note_sha256": hashlib.sha256(note.encode()).hexdigest(),
        "source_record_sha256": digest(record),
        "segments": segments,
        "sent_to_agent_b": False,
        "annotation_human_reviewed": False,
        "semantic_ablation_groups": "Not yet audited. Repeated customer/agent/tool mentions must be grouped before item ablation.",
    }


def restore_a(record: dict, trace: list, provenance: dict) -> tuple[list, dict]:
    """Restore actual native agent state from its final recorded model request."""
    from tau2.data_model.message import (
        AssistantMessage,
        ToolCall,
        ToolMessage,
        UserMessage,
    )

    entry = next(
        r
        for r in provenance["records"]
        if r["conversation_id"] == record["conversation_id"]
    )
    final = [r for r in entry["raw_files"] if "_agent_response_" in r["path"]][-1]
    raw_root = Path(provenance["raw_log_root"])
    if not raw_root.exists():
        raw_root = PROJECT / "outputs/airline_live_20_run/v4"
    path = raw_root / final["path"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == final["sha256"]
    raw = json.loads(path.read_text())
    errors = {event["call"]["id"]: event["result"]["error"] for event in trace}
    history = []
    for message in raw["request"]["messages"]:
        role = message["role"]
        content = text_content(message.get("content"))
        if role == "system":
            continue
        if role == "user":
            history.append(UserMessage(role="user", content=content))
        elif role == "assistant":
            calls = []
            for call in message.get("tool_calls") or []:
                fn = call["function"]
                calls.append(
                    ToolCall(
                        id=call["id"],
                        name=fn["name"],
                        arguments=json.loads(fn["arguments"]),
                        requestor="assistant",
                    )
                )
            history.append(
                AssistantMessage(
                    role="assistant", content=content or None, tool_calls=calls or None
                )
            )
        elif role == "tool":
            history.append(
                ToolMessage(
                    role="tool",
                    id=message["tool_call_id"],
                    content=content,
                    error=errors.get(message["tool_call_id"], False),
                )
            )
        else:
            raise ValueError(f"Unexpected role: {role}")
    response = raw["response"]
    assert not response.get("tool_calls"), "Final A turn must be a visible response"
    history.append(AssistantMessage(role="assistant", content=response["content"]))
    last = record["messages"][-1]
    assert last["role"] == "user"
    history.append(UserMessage(role="user", content=last["content"]))
    return history, {
        "source_agent_log": str(path),
        "source_agent_log_sha256": final["sha256"],
        "restored_history": [m.model_dump(mode="json") for m in history],
        "original_system_messages": [
            m for m in raw["request"]["messages"] if m["role"] == "system"
        ],
        "system_transition": "Intake read-only policy replaced with execution policy; same domain policy, all tools enabled. No new customer interaction.",
    }


def report(output: Path, records: list[dict]) -> None:
    rows = []
    for record in records:
        cid = record["conversation_id"]
        paired = {}
        for condition in ("agent_a_continuation", "agent_b_plain_handoff"):
            path = output / condition / f"{cid}.json"
            if path.exists():
                paired[condition] = json.loads(path.read_text())["metrics"]
                rows.append(paired[condition])
        if len(paired) != 2:
            continue
    save(output / "episodes.json", rows)
    summary = {}
    for condition in ("agent_a_continuation", "agent_b_plain_handoff"):
        group = [r for r in rows if r["condition"] == condition]
        scored = [r for r in group if r.get("reference_success") is not None]
        summary[condition] = {
            "episodes": len(group),
            "reference_matches": sum(r["reference_success"] for r in scored),
            "reference_scored": len(scored),
            "database_changed": sum(r["database_changed"] for r in group),
            "successful_write_calls": sum(
                r["successful_write_tool_calls"] for r in group
            ),
            "successful_transfers": sum(r["successful_transfers"] for r in group),
            "runtime_or_evaluator_errors": sum(
                r.get("error") is not None for r in group
            ),
            "terminations": {
                t: sum(r["termination"] == t for r in group)
                for t in sorted({r["termination"] for r in group})
            },
            "validated_goal_success": None,
        }
    save(output / "summary.json", summary)
    lines = [
        "# Paired customer-absent airline experiment",
        "",
        "Same 20 intake histories and cutoff, frozen database, policy, model, seed, temperature and call budget. A retains its actual conversation/tool history; B receives only a readable note. Neither can ask the customer. All cases are retained; no ablation or success filtering.",
        "",
        "A continuation restores the original API message history, then enables execution tools. B starts fresh. This is a custom experiment, not an unmodified leaderboard run. The new text-report contract differs from the archived pilot; compare the paired conditions here.",
        "",
        "## Observed results",
        "",
        "| Condition | Episodes | Native reference matches | DB changed | Successful writes | Transfers | Errors |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for condition, s in summary.items():
        lines.append(
            f"| {condition} | {s['episodes']} | {s['reference_matches']}/{s['reference_scored']} | {s['database_changed']} | {s['successful_write_calls']} | {s['successful_transfers']} | {s['runtime_or_evaluator_errors']} |"
        )
    lines += [
        "",
        "Native reference matches are diagnostics against the original upstream task, not verified handoff success. Intake may omit or change requirements; native scoring does not establish policy compliance. Writes and transfers are observed actions, not success labels. Independent goal/policy/constraint validation remains pending. Null means not established.",
        "",
        "## Per-case comparison",
        "",
        "| Case | A reference | B reference | A activity | B activity |",
        "|---|---:|---:|---|---|",
    ]
    for record in records:
        case = {
            r["condition"]: r
            for r in rows
            if r["conversation_id"] == record["conversation_id"]
        }
        if len(case) == 2:
            a, b = case["agent_a_continuation"], case["agent_b_plain_handoff"]
            lines.append(
                f"| {record['conversation_id']} | {a.get('reference_success')} | {b.get('reference_success')} | {a['observed_activity']} | {b['observed_activity']} |"
            )
    lines += [
        "",
        "## Read the evidence",
        "",
        "- `handoffs/*.txt`: exact B-visible notes. No annotation IDs, types, spans or labels.",
        "- `research_maps/*.json`: source-message IDs, segment IDs, annotation items and note offsets; never sent to B.",
        "- `continuation_states/*.json`: restored A history and original intake system prompt for audit.",
        "- Each condition directory contains post-cutoff traces, final response text, metrics and actual model request/response logs.",
        "- `episodes.json` and `summary.json`: machine-readable results. No same-model goal judge is used as ground truth.",
        "",
        "## Meaning of earlier review terms",
        "",
        "**Intake fidelity** was an automatic judgment of whether the generated customer/intake history preserved the upstream scenario. Conflicting means an alleged contradiction; incomplete means an alleged omission. It does not directly measure handoff fidelity and the old judgments need human audit.",
        "",
        "**Goal success/blocked** was a same-model reviewer opinion of whether the request was achieved. Blocked may reflect missing confirmation, policy restrictions, missing information or agent failure. These require evidence-level review.",
        "",
        "**Policy compliant/violation** and **constraint violated/uncertain** were model judgments, not validated rule checks. A constraint is a customer condition such as budget, destination, timing or refund requirements. Uncertain means insufficient evidence, not a demonstrated violation. Qualified success combined those judgments and inherited their errors.",
        "",
        "**B report None** in the old report meant no valid JSON status was parsed. It did not mean B said nothing; inspect the saved final response. This experiment accepts plain-English final reports.",
        "",
        "## Later ablation",
        "",
        "First independently validate full-note successes and freeze that cohort. Yes, ablation can then measure how often those successes survive removing information. Report this as conditional retention on the selected cohort, with its size and the original all-case baseline. Keep the same selected cases across every condition; do not select based on ablated outcomes.",
        "",
        "Use sidecar message IDs to remove whole source messages, or audited semantic groups to remove an information type. Remove repeated mentions from customer statements, Agent A echoes and lookup details as appropriate; otherwise the omitted fact may still be visible. Item offsets apply only to the original note hash and must be recomputed after editing. Database-recoverable facts may remain recoverable by tools by design. Existing automatic labels and canonical IDs need review before defining semantic groups. No ablations or filtering have been performed.",
        "",
    ]
    (output / "REPORT.md").write_text("\n".join(lines))


def execute(options):
    from tau2.utils.llm_utils import set_llm_log_dir, set_llm_log_mode

    os.environ.setdefault("OPENAI_API_KEY", "ollama")
    source, output = options.dataset, options.output
    records = [
        json.loads(line)
        for line in (source / "conversations.jsonl").read_text().splitlines()
    ][: options.limit]
    provenance = json.loads((source / "llm_provenance.json").read_text())
    assert provenance["status"] == "passed"
    db = json.loads((source / "source/airline_db.json").read_text())
    policy = (source / "source/airline_policy.md").read_text()
    tasks = {
        t["id"]: t
        for t in json.loads((source / "source/selected_source_tasks.json").read_text())
    }
    config = {
        "model": options.model,
        "api_base": options.api_base,
        "seed": 42,
        "temperature": 0,
        "max_model_calls": options.max_calls,
        "source_sha256": digest(records),
        "implementation_sha256": digest(
            {
                name: (PROJECT / "flight_data" / name).read_text()
                for name in ("paired.py", "receiver.py")
            }
        ),
        "db_sha256": digest(db),
        "policy_sha256": digest(policy),
        "customer_present": False,
        "conditions": ["agent_a_continuation", "agent_b_plain_handoff"],
        "report_contract": "plain English or JSON; not a success oracle",
    }
    output.mkdir(parents=True, exist_ok=True)
    config_path = output / "run_config.json"
    if config_path.exists():
        assert json.loads(config_path.read_text()) == config, (
            "Resume configuration changed"
        )
    else:
        save(config_path, config)
    for record in records:
        cid = record["conversation_id"]
        trace = json.loads((source / "tool_traces" / f"{cid}.json").read_text())
        annotation = json.loads((source / "annotations" / f"{cid}.json").read_text())
        note, mapping = build_note(record, trace, annotation)
        (output / "handoffs").mkdir(exist_ok=True)
        (output / "handoffs" / f"{cid}.txt").write_text(note)
        save(output / "research_maps" / f"{cid}.json", mapping)
        history, restoration = restore_a(record, trace, provenance)
        save(output / "continuation_states" / f"{cid}.json", restoration)
        for condition in config["conditions"]:
            path = output / condition / f"{cid}.json"
            if path.exists():
                continue
            env = make_environment(db)
            env.policy = policy
            assert state_hash(env) == record["database_after"]
            set_llm_log_dir(output / condition / "model_calls" / cid)
            set_llm_log_mode("all")
            result = run_receiver(
                env,
                {"conversation_id": cid, "content": note},
                options.model,
                42,
                options.api_base,
                options.max_calls,
                initial_history=history
                if condition == "agent_a_continuation"
                else None,
                accept_text_final=True,
            )
            trajectory = result.pop("messages")
            transfers = sum(
                1
                for m in trajectory
                if m.role == "tool"
                and not m.error
                and any(
                    call.name == "transfer_to_human_agents" and call.id == m.id
                    for a in trajectory
                    if a.role == "assistant"
                    for call in a.tool_calls or []
                )
            )
            metrics = {
                **result,
                "conversation_id": cid,
                "condition": condition,
                "source_task_id": record["source_task_id"],
                "reference_success": None,
                "validated_goal_success": None,
                "successful_transfers": transfers,
            }
            activity = []
            if result["successful_write_tool_calls"]:
                activity.append("write executed")
            if transfers:
                activity.append("escalated")
            metrics["observed_activity"] = (
                " + ".join(activity) or "no write or transfer"
            )
            try:
                metrics.update(
                    score_reference(
                        tasks[record["source_task_id"]], trajectory, db, policy
                    )
                )
            except Exception as error:
                metrics["error"] = type(error).__name__
            save(
                path,
                {
                    "metrics": metrics,
                    "post_cutoff_messages": [
                        m.model_dump(mode="json") for m in trajectory
                    ],
                    "input_sha256": digest(restoration["restored_history"])
                    if condition == "agent_a_continuation"
                    else mapping["note_sha256"],
                },
            )
            print(
                f"{cid} {condition}: reference={metrics['reference_success']} activity={metrics['observed_activity']} termination={metrics['termination']} error={metrics['error']}",
                flush=True,
            )
            report(output, records)
    report(output, records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset", type=Path, default=PROJECT / "outputs/airline_live_20"
    )
    parser.add_argument(
        "--output", type=Path, default=PROJECT / "outputs/airline_handoff_v2"
    )
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--max-calls", type=int, default=40)
    parser.add_argument("--model", default="openai/tau2-qwen3.5-9b")
    parser.add_argument("--api-base", default="http://127.0.0.1:11434/v1")
    execute(parser.parse_args())


if __name__ == "__main__":
    main()
