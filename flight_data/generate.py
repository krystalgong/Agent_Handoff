"""Generate intake histories without labels, handoff notes, or database writes.

The scripted mode is a transparent pilot fixture, not an LLM experiment. Live mode
uses tau's LLMAgent, UserSimulator, and real airline environment.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT = Path(__file__).resolve().parents[1]
SCENARIOS = Path(__file__).with_name("scenarios.json")
READY = "###REQUEST_READY###"
READ_TOOLS = frozenset(
    {
        "get_user_details",
        "get_reservation_details",
        "list_all_airports",
        "search_direct_flight",
        "search_onestop_flight",
        "get_flight_status",
        "calculate",
    }
)


def digest(value: Any) -> str:
    """Hash a JSON-compatible value independently of dictionary ordering."""
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def load_source(repo: Path) -> tuple[dict, dict[str, dict], dict]:
    """Load pinned upstream data, excluding grading criteria from agent input."""
    domain = repo / "data/tau2/domains/airline"
    db = json.loads((domain / "db.json").read_text())
    tasks = {t["id"]: t for t in json.loads((domain / "tasks.json").read_text())}
    commit = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip()
    provenance = {
        "repository": "https://github.com/sierra-research/tau2-bench",
        "commit": commit,
        "database_sha256": hashlib.sha256(
            (domain / "db.json").read_bytes()
        ).hexdigest(),
        "tasks_sha256": hashlib.sha256(
            (domain / "tasks.json").read_bytes()
        ).hexdigest(),
        "policy_sha256": hashlib.sha256(
            (domain / "policy.md").read_bytes()
        ).hexdigest(),
        "scenarios_sha256": hashlib.sha256(SCENARIOS.read_bytes()).hexdigest(),
        "simulated_time": "2024-05-15T15:00:00 EST (upstream benchmark clock)",
    }
    return db, tasks, provenance


def make_environment(db: dict):
    """Build a fresh tau airline environment for each conversation."""
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    from tau2.domains.airline.data_model import FlightDB
    from tau2.domains.airline.environment import get_environment

    return get_environment(db=FlightDB.model_validate(db))


def state_hash(env) -> str:
    """Fingerprint all tool-visible airline database state."""
    return digest(env.tools.db.model_dump(mode="json"))


def lookup(env, name: str, arguments: dict, call_id: str):
    """Execute only an explicitly allowed read operation in the real environment."""
    from tau2.data_model.message import ToolCall

    if name not in READ_TOOLS:
        raise ValueError(f"Intake forbids tool: {name}")
    call = ToolCall(id=call_id, name=name, arguments=arguments, requestor="assistant")
    result = env.get_response(call)
    if result.error:
        raise ValueError(f"Read tool failed: {name}: {result.content}")
    return call, result


def denied_intake_transfer(call):
    """Return a dispatcher rejection; never invoke the environment transfer tool."""
    from tau2.data_model.message import ToolMessage

    return ToolMessage(
        role="tool",
        id=call.id,
        name=call.name,
        content="Intake dispatcher denied transfer: only Agent B may execute or transfer. Record the need for escalation in the handoff and continue gathering the final customer request.",
        error=True,
    )


def add_message(messages: list[dict], role: str, content: str) -> None:
    """Append a stable, annotation-free message identifier and visible text."""
    if not content.strip():
        raise ValueError("Empty visible message")
    messages.append(
        {"id": f"m{len(messages) + 1:03d}", "role": role, "content": content.strip()}
    )


def scripted_conversation(spec: dict, task: dict, env) -> tuple[list, list]:
    """Render an authored pilot dialogue and execute its actual database lookups."""
    instructions = task["user_scenario"]["instructions"]
    uid = re.search(r"[a-z]+_[a-z]+_\d+", instructions["known_info"])[0]
    messages: list[dict] = []
    trace: list[dict] = []
    add_message(
        messages,
        "assistant",
        "Hello. I can help review your travel details. What is your user ID and which trip is this about?",
    )
    add_message(messages, "user", spec["opening"])
    add_message(
        messages,
        "assistant",
        "Can you share the confirmation number, or describe the route and dates if you don't have it?",
    )
    add_message(messages, "user", spec["locator"])

    def read(name: str, arguments: dict) -> None:
        call, result = lookup(env, name, arguments, f"call_{len(trace) + 1:03d}")
        trace.append(
            {
                "after_message_id": messages[-1]["id"],
                "call": call.model_dump(mode="json"),
                "result": result.model_dump(mode="json"),
            }
        )

    read("get_user_details", {"user_id": uid})
    # Inspect all of this account's reservations when the customer provides a
    # description instead of a booking ID. No grading trajectory is consulted.
    reservations = env.tools.db.users[uid].reservations
    rid = spec["reservation_id"]
    if rid is not None and rid not in reservations:
        raise ValueError(f"Reservation {rid} does not belong to {uid}")
    if rid and rid in spec["locator"]:
        to_read = [rid]
    else:
        to_read = reservations
    for reservation_id in to_read:
        read("get_reservation_details", {"reservation_id": reservation_id})
    if rid:
        r = env.tools.db.reservations[rid]
        acknowledgement = (
            f"I located reservation {rid}, recorded as {r.origin} to {r.destination} "
            f"in {r.cabin.replace('_', ' ')}. "
        )
    else:
        acknowledgement = "I have retrieved the account and its existing reservations. "
    add_message(messages, "assistant", acknowledgement + spec["question"])
    add_message(messages, "user", spec["details"])
    for question, answer in spec["followups"]:
        add_message(messages, "assistant", question)
        add_message(messages, "user", answer)
    add_message(
        messages,
        "assistant",
        "Before I pass this on for review, please state your final request, including any conditions that must be kept.",
    )
    add_message(messages, "user", spec["request"])
    return messages, trace


def live_conversation(
    task: dict,
    env,
    agent_model: str,
    user_model: str,
    seed: int,
    api_base: str | None,
    min_turns: int,
    max_calls: int,
    llm_options: dict | None = None,
) -> tuple[list, list]:
    """Run separate stateful LLM participants, stopping on a customer marker.

    A controller requests a final customer reply at the configured turn count.
    It strips control markers and stops at that reply, regardless of whether
    the local model counts correctly. Scenario fidelity requires separate review.
    Attempted writes fail the episode; there is no scripted dialogue fallback.
    """
    from tau2.agent.llm_agent import LLMAgent
    from tau2.data_model.message import (
        AssistantMessage,
        MultiToolMessage,
        SystemMessage,
        UserMessage,
    )
    from tau2.user.user_simulator import UserSimulator

    args: dict = {"temperature": 0.4, "seed": seed}
    args.update(llm_options or {})
    if api_base:
        args["api_base"] = api_base
    intake_policy = (
        env.get_policy()
        + "\n\n"
        + (
            "INTAKE STAGE: collect travel context, identifiers, constraints, and the "
            "customer's final request for a different execution agent. You may only "
            "look up records, search flights, and calculate prices; you cannot write "
            "to the database. Do not claim to have executed a requested change. "
            "Use these reads to establish the exact proposed action and price. "
            "Before handing off a proposed booking or modification, explain its "
            "specific details and obtain the customer's explicit confirmation, as "
            "required by airline policy. A general request is not confirmation of "
            "an unspecified purchase. If information or authorization remains "
            "missing, preserve that fact; do not invent it. Only Agent B will "
            "execute actions after the customer leaves. Ask short clarifying "
            "questions, then invite a consolidated final request. "
            "Never reveal a REQUEST_READY marker. "
            "IMPORTANT: transfer_to_human_agents is NOT available during intake. "
            "Do not call it or any unlisted tool. If policy requires a human transfer, "
            "explain that the next execution agent must handle that transfer and "
            "continue gathering the customer request. You are not executing or "
            "terminating the service interaction; only preparing its handoff."
        )
    )
    agent = LLMAgent(
        tools=[t for t in env.get_tools() if t.name in READ_TOOLS],
        domain_policy=intake_policy,
        llm=agent_model,
        llm_args=dict(args),
    )
    scenario = task["user_scenario"]
    user_instructions = (
        json.dumps(scenario, ensure_ascii=False)
        + "\n\n"
        + (
            "This is an intake-only adaptation of the scenario. Answer as the customer, "
            "using only the supplied customer scenario and the visible conversation. "
            "Do not invent booking facts, new constraints, or completed actions. "
            f"Use at least {min_turns} customer messages: provide identification, trip "
            "context, and relevant conditions over several turns. After sufficient "
            "intake, end with a consolidated actionable request, preserving applicable "
            f"conditions, followed by {READY}. Do not output that marker earlier. "
            "You will leave immediately afterwards. Do not approve a specific "
            "purchase or modification until its details have been explained and "
            "they satisfy your scenario. Do not claim that a proposed "
            "action has already been performed. Do not use other stop markers. "
            "Do not volunteer conditional fallback instructions before their trigger."
        )
    )
    customer = UserSimulator(
        llm=user_model, instructions=user_instructions, llm_args=dict(args)
    )
    first = AssistantMessage(
        role="assistant",
        content="Hello. What is your user ID and which trip do you need help reviewing?",
    )
    agent_state = agent.get_init_state(message_history=[first])
    original_agent_system_messages = list(agent_state.system_messages)
    original_agent_tools = list(agent.tools)
    intake_reads_this_turn = 0
    user_state = customer.get_init_state()
    # The stock simulator's end-of-service/transfer markers conflict with an
    # intake-only boundary. Keep the original scenario, with one coherent
    # customer prompt rather than contradictory global termination rules.
    original_user_system_messages = [
        SystemMessage(
            role="system",
            content="You are the CUSTOMER in a realistic airline service conversation, not the service agent. Stay in character. Do not invent account details or consent. Follow only the supplied customer scenario and intake control.\n\n"
            + user_instructions,
        )
    ]
    messages: list[dict] = []
    trace: list[dict] = []
    add_message(messages, "assistant", first.content)
    incoming = first
    next_role = "user"
    customer_turns = 0
    pending_preambles = []
    for _ in range(max_calls):
        if next_role == "user":
            # A bounded intake boundary prevents the customer simulator from
            # waiting for execution, which belongs exclusively to Agent B.
            turn_number = customer_turns + 1
            control = (
                f"INTAKE CONTROL: This is customer reply {turn_number} of {min_turns}. "
                + (
                    "This is your final reply before leaving. State your final request or confirmation and essential conditions, and finish with ###REQUEST_READY###. Do not wait for execution and do not invent consent or completed changes."
                    if turn_number >= min_turns
                    else "Answer the current question using your scenario. Do not emit any stop or request-ready marker yet."
                )
            )
            user_state.system_messages = original_user_system_messages + [
                SystemMessage(role="system", content=control)
            ]
            response, user_state = customer.generate_next_message(incoming, user_state)
            if response.is_tool_call() or not response.content:
                raise ValueError("Customer produced a tool call or empty message")
            customer_turns += 1
            text = response.content
            # Orchestration, rather than the model's unreliable token counting,
            # determines the cutoff. Control markers are not customer speech.
            for marker in (READY, "###STOP###", "###TRANSFER###", "###OUT-OF-SCOPE###"):
                text = text.replace(marker, "")
            text = text.strip()
            if customer_turns >= min_turns:
                add_message(messages, "user", text)
                return messages, trace
            add_message(messages, "user", text)
            incoming = UserMessage(role="user", content=text)
            next_role = "assistant"
        else:
            if intake_reads_this_turn >= 16:
                agent.tools = []
                agent_state.system_messages = original_agent_system_messages + [
                    SystemMessage(
                        role="system",
                        content="Intake lookup budget reached for this turn. Tools are disabled. Give a short customer-facing summary of established facts and ask for the remaining conditions or final request. Further optimization/search belongs to Agent B. Do not claim unexecuted actions or invent prices/consent.",
                    )
                ]
            else:
                agent.tools = original_agent_tools
                agent_state.system_messages = original_agent_system_messages
            response, agent_state = agent.generate_next_message(incoming, agent_state)
            if response.is_tool_call():
                # Ollama can return narration alongside tool calls. Preserve it
                # in the raw trace and include it in the next complete visible
                # assistant turn; the customer does not respond mid-tool-turn.
                if response.content:
                    pending_preambles.append(response.content)
                results = []
                for original_call in response.tool_calls:
                    intake_reads_this_turn += 1
                    denied = original_call.name == "transfer_to_human_agents"
                    if denied:
                        call, result = (
                            original_call,
                            denied_intake_transfer(original_call),
                        )
                    else:
                        call, result = lookup(
                            env,
                            original_call.name,
                            original_call.arguments,
                            original_call.id,
                        )
                    trace.append(
                        {
                            "dispatch_status": "denied_not_executed"
                            if denied
                            else "executed_read",
                            "after_message_id": messages[-1]["id"],
                            "call": call.model_dump(mode="json"),
                            "result": result.model_dump(mode="json"),
                            "assistant_preamble": response.content,
                            "transport_adapter": "mixed narration retained; batched reads executed sequentially",
                        }
                    )
                    results.append(result)
                incoming = (
                    results[0]
                    if len(results) == 1
                    else MultiToolMessage(role="tool", tool_messages=results)
                )
                # Keep the turn with Agent A until it produces customer-facing text.
            else:
                text = response.content or ""
                if any(
                    marker in text for marker in (READY, "###STOP###", "###TRANSFER###")
                ):
                    raise ValueError(
                        "Agent terminated intake or emitted customer marker"
                    )
                text = "\n".join(pending_preambles + [text])
                pending_preambles.clear()
                intake_reads_this_turn = 0
                add_message(messages, "assistant", text)
                incoming = response.model_copy(update={"content": text})
                next_role = "user"
    raise ValueError(f"No valid final customer request within {max_calls} model calls")


def check_conversation(record: dict) -> None:
    """Check visible structure and no-write invariants without adding labels."""
    messages = record["messages"]
    if len(messages) < 8 or len(messages) % 2:
        raise ValueError("Expected at least four complete intake exchanges")
    for i, message in enumerate(messages):
        expected = "assistant" if i % 2 == 0 else "user"
        if message["role"] != expected or message["id"] != f"m{i + 1:03d}":
            raise ValueError("Broken message order or ID")
        if not message["content"].strip() or "###" in message["content"]:
            raise ValueError("Empty message or leaked control marker")
        if set(message) != {"id", "role", "content"}:
            raise ValueError("Unexpected message fields; annotations are out of scope")
    if record["stop"]["message_id"] != messages[-1]["id"]:
        raise ValueError("Stop must reference the final customer message")
    if record["database_before"] != record["database_after"]:
        raise ValueError("Intake changed the database")


def export_bundle(records: list[dict], traces: list[list], destination: Path) -> None:
    """Write JSONL, individual JSON/Markdown, a review index, and tool traces."""
    import csv

    for name in ("conversations", "tool_traces"):
        (destination / name).mkdir()
    with (destination / "conversations.jsonl").open("w") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    combined = [
        "# Airline intake conversations\n",
        "Scripted pilot data with real read-tool execution. See manifest.json for generation mode.\n"
        if records[0]["generation"]["mode"] == "scripted"
        else "Live model-generated intake histories. See manifest.json.\n",
    ]
    with (destination / "index.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "conversation_id",
                "source_task_id",
                "customer_messages",
                "tool_calls",
                "generation_mode",
            ]
        )
        for record, trace in zip(records, traces, strict=True):
            cid = record["conversation_id"]
            writer.writerow(
                [
                    cid,
                    record["source_task_id"],
                    len(record["messages"]) // 2,
                    len(trace),
                    record["generation"]["mode"],
                ]
            )
            (destination / "conversations" / f"{cid}.json").write_text(
                json.dumps(record, indent=2, ensure_ascii=False) + "\n"
            )
            (destination / "tool_traces" / f"{cid}.json").write_text(
                json.dumps(trace, indent=2, ensure_ascii=False) + "\n"
            )
            lines = [f"## {cid} · source task {record['source_task_id']}\n"]
            for message in record["messages"]:
                speaker = "Customer" if message["role"] == "user" else "Agent A"
                lines.append(f"**{message['id']} — {speaker}:** {message['content']}\n")
            lines.append(
                "*Stopped at the final customer request. No requested booking action was executed.*\n"
            )
            (destination / "conversations" / f"{cid}.md").write_text("\n".join(lines))
            combined.extend(lines)
    (destination / "conversations.md").write_text("\n".join(combined))


def generate(options: argparse.Namespace) -> None:
    """Generate and validate a complete batch before publishing its directory."""
    repo = options.repo.resolve()
    output = options.output.resolve()
    if output.exists():
        raise ValueError(f"Output already exists; choose a new directory: {output}")
    if options.mode == "live":
        from dotenv import load_dotenv

        load_dotenv(repo / ".env", override=False)
    db, tasks, provenance = load_source(repo)
    specs = json.loads(SCENARIOS.read_text())
    selected_ids = getattr(options, "task_ids", None)
    if selected_ids:
        if options.mode != "live":
            raise ValueError(
                "--task-ids is for live upstream tasks, not scripted templates"
            )
        if len(set(selected_ids)) != len(selected_ids) or any(
            tid not in tasks for tid in selected_ids
        ):
            raise ValueError("--task-ids must be unique, existing upstream task IDs")
        specs = [{"task_id": tid} for tid in selected_ids]
    if not 1 <= options.count <= len(specs):
        raise ValueError(f"--count must be between 1 and {len(specs)}")
    if options.mode == "live" and not options.agent_model:
        raise ValueError(
            "Live generation requires --agent-model and provider credentials or a local server"
        )
    records: list[dict] = []
    traces: list[list] = []
    for i, spec in enumerate(specs[: options.count], start=1):
        task = tasks[spec["task_id"]]
        if task.get("initial_state") is not None:
            raise ValueError(
                "This intake adapter currently supports tasks with null initial_state only"
            )
        env = make_environment(db)
        before = state_hash(env)
        checkpoint_dir = getattr(options, "checkpoint_dir", None)
        checkpoint = (
            checkpoint_dir / f"airline_{i:03d}.json" if checkpoint_dir else None
        )
        if checkpoint and checkpoint.exists():
            cached = json.loads(checkpoint.read_text())
            record, trace = cached["record"], cached["trace"]
            if (
                record["source_task_id"] != task["id"]
                or record["source_commit"] != provenance["commit"]
                or record["database_before"] != before
            ):
                raise ValueError("Checkpoint source/state does not match this run")
            check_conversation(record)
            records.append(record)
            traces.append(trace)
            print(f"Resumed {record['conversation_id']}", flush=True)
            continue
        if options.mode == "scripted":
            messages, trace = scripted_conversation(spec, task, env)
        else:
            from tau2.utils.llm_utils import set_llm_log_dir, set_llm_log_mode

            for attempt in range(getattr(options, "attempts", 1)):
                env = make_environment(db)
                if checkpoint_dir:
                    set_llm_log_dir(
                        checkpoint_dir
                        / "model_calls"
                        / f"airline_{i:03d}_attempt_{attempt + 1}"
                    )
                    set_llm_log_mode("all")
                try:
                    messages, trace = live_conversation(
                        task,
                        env,
                        options.agent_model,
                        options.user_model or options.agent_model,
                        options.seed + i - 1 + attempt * 1000,
                        options.api_base,
                        options.min_customer_turns,
                        options.max_model_calls,
                        {
                            "reasoning_effort": getattr(
                                options, "reasoning_effort", "none"
                            ),
                            "extra_body": {
                                "reasoning_effort": getattr(
                                    options, "reasoning_effort", "none"
                                )
                            },
                            "max_tokens": getattr(options, "max_response_tokens", 1536),
                            "timeout": 180,
                            "num_retries": 0,
                        },
                    )
                    break
                except (ValueError, AssertionError) as error:
                    if checkpoint_dir:
                        checkpoint_dir.mkdir(parents=True, exist_ok=True)
                        with (checkpoint_dir / "failed_attempts.jsonl").open(
                            "a"
                        ) as stream:
                            stream.write(
                                json.dumps(
                                    {
                                        "conversation_id": f"airline_{i:03d}",
                                        "task_id": task["id"],
                                        "attempt": attempt + 1,
                                        "error": str(error),
                                    }
                                )
                                + "\n"
                            )
                    print(
                        f"Task {task['id']} attempt {attempt + 1} rejected: {error}",
                        flush=True,
                    )
                    if attempt + 1 == getattr(options, "attempts", 1):
                        raise
        record = {
            "schema_version": "1.0",
            "conversation_id": f"airline_{i:03d}",
            "domain": "airline",
            "source_task_id": task["id"],
            "source_commit": provenance["commit"],
            "generation": {
                "mode": options.mode,
                "agent_model": options.agent_model if options.mode == "live" else None,
                "customer_model": (options.user_model or options.agent_model)
                if options.mode == "live"
                else None,
                "seed": options.seed + i - 1 if options.mode == "live" else None,
                "successful_attempt": attempt + 1 if options.mode == "live" else None,
                "actual_seed": options.seed + i - 1 + attempt * 1000
                if options.mode == "live"
                else None,
                "tool_execution": "tau2_airline_read_only",
                "intake_protocol": "bounded_four_reply_intake_v4"
                if options.mode == "live"
                else None,
                "dialogue_source": "upstream_scenario_llm_simulation"
                if options.mode == "live"
                else "authored_scripted_pilot",
            },
            "messages": messages,
            "stop": {
                "reason": "final_customer_request",
                "message_id": messages[-1]["id"],
            },
            "database_before": before,
            "database_after": state_hash(env),
        }
        check_conversation(record)
        if checkpoint:
            checkpoint.parent.mkdir(parents=True, exist_ok=True)
            checkpoint.write_text(
                json.dumps({"record": record, "trace": trace}, indent=2) + "\n"
            )
        records.append(record)
        traces.append(trace)
        print(
            f"Validated {record['conversation_id']} (task {task['id']}, {len(messages) // 2} customer turns)",
            flush=True,
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".airline-data-", dir=output.parent))
    try:
        export_bundle(records, traces, temporary)
        source_dir = temporary / "source"
        source_dir.mkdir()
        for source_name, target_name in [
            ("db.json", "airline_db.json"),
            ("policy.md", "airline_policy.md"),
        ]:
            shutil.copyfile(
                repo / "data/tau2/domains/airline" / source_name,
                source_dir / target_name,
            )
        # Research-side references stay separate from messages and tool traces.
        (source_dir / "selected_source_tasks.json").write_text(
            json.dumps([tasks[r["source_task_id"]] for r in records], indent=2) + "\n"
        )
        (temporary / "manifest.json").write_text(
            json.dumps(
                {
                    **provenance,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "generation_mode": options.mode,
                    "count": len(records),
                    "source_task_ids": [r["source_task_id"] for r in records],
                    "customer_turns": sum(len(r["messages"]) // 2 for r in records),
                    "tool_calls": sum(map(len, traces)),
                    "all_database_states_unchanged": True,
                    "scope": "Generation-stage intake data; downstream annotation, handoff, and receiver artifacts are separate",
                    "selection": f"{len(records)} explicitly selected upstream task adaptations, not a random sample",
                    "scripted_limitations": "Authored dialogue templates; no LLM participants or benchmark scores"
                    if options.mode == "scripted"
                    else None,
                },
                indent=2,
            )
            + "\n"
        )
        shutil.copyfile(PROJECT / "README.md", temporary / "README.md")
        os.rename(temporary, output)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    print(f"Saved {len(records)} conversations to {output}")


def main() -> None:
    """Parse the generation CLI; never infer a live model or expose credentials."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=PROJECT / "tau2-bench")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=["scripted", "live"], required=True)
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument(
        "--task-ids",
        nargs="+",
        help="Optional explicit upstream task IDs, live mode only; use --count to match the desired number",
    )
    parser.add_argument("--agent-model")
    parser.add_argument("--user-model")
    parser.add_argument(
        "--api-base", help="Optional LiteLLM API base for a compatible local server"
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--min-customer-turns", type=int, default=4)
    parser.add_argument("--max-model-calls", type=int, default=60)
    parser.add_argument("--max-response-tokens", type=int, default=1536)
    parser.add_argument("--reasoning-effort", default="none")
    parser.add_argument("--attempts", type=int, default=1)
    parser.add_argument("--checkpoint-dir", type=Path)
    options = parser.parse_args()
    if (
        options.min_customer_turns < 4
        or options.max_model_calls < 2 * options.min_customer_turns
    ):
        parser.error("Require at least 4 customer turns and enough model calls")
    try:
        generate(options)
    except (ValueError, ImportError, FileNotFoundError) as error:
        parser.exit(1, f"Generation failed: {error}\n")


if __name__ == "__main__":
    main()
