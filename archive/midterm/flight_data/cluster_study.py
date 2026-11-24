"""One-version-per-scenario 72B intake, annotations, full handoffs and single-item ablations.

Run `python -m flight_data.cluster_study --help`. No command silently uses Ollama.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from flight_data.cluster_client import Client, save, sha
from flight_data.generate import PROJECT, READ_TOOLS, state_hash
from flight_data.item_notes import (
    annotate,
    decode,
    field_value,
    plan_ablations,
    render,
)
from flight_data.state_workflow import (
    INTAKE_DENIAL_TEXT,
    fresh_case,
    import_record,
    native_history,
    native_score,
    reference_intake,
)

B_FIELDS = [
    "conversation_id",
    "task_id",
    "variant",
    "condition",
    "seed",
    "model",
    "status",
    "error",
    "omitted_group_ids",
    "recoverability_type",
    "information_type",
    "f_enforcement",
    "annotation_reviewed",
    "handoff_characters",
    "handoff_bytes",
    "handoff_tokens",
    "handoff_tokens_saved",
    "prompt_tokens",
    "completion_tokens",
    "token_usage_complete",
    "model_calls",
    "execution_seconds",
    "model_seconds",
    "tool_seconds",
    "read_tool_calls",
    "write_tool_calls",
    "successful_write_tool_calls",
    "tool_errors",
    "database_changed",
    "goal_before",
    "goal_after",
    "planted_constraint_violated",
    "goal_and_no_planted_violation",
    "native_reference_match",
    "evaluator_error",
    "validated_task_success",
    "human_reviewed",
    "target_recovery_observed",
    "delta_execution_seconds",
    "delta_prompt_tokens",
    "delta_completion_tokens",
    "delta_read_tool_calls",
    "baseline_goal_proxy",
    "goal_proxy_lost",
    "native_reference_lost",
    "final_report",
    "trace_file",
    "handoff_file",
    "started_utc",
    "input_kind",
    "intake_denied_calls",
]
A_FIELDS = [
    "conversation_id",
    "task_id",
    "variant",
    "model",
    "status",
    "error",
    "customer_turns",
    "model_calls",
    "prompt_tokens",
    "completion_tokens",
    "token_usage_complete",
    "intake_seconds",
    "model_seconds",
    "tool_seconds",
    "read_tool_calls",
    "denied_nonread_calls",
    "database_changed",
    "cutoff_rule",
    "trace_file",
]
PLAN_FIELDS = [
    "conversation_id",
    "condition",
    "omitted_group_id",
    "omitted_item_ids",
    "recoverability_type",
    "information_type",
    "eligible",
    "exclusion_reason",
    "annotation_reviewed",
    "human_review_required",
]


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".csv.tmp")
    with temporary.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: "" if v is None else v for k, v in row.items()})
    temporary.replace(path)


def usage(messages):
    participants = [
        m
        for m in messages
        if m.role in {"assistant", "user"}
        and (
            getattr(m, "generation_time_seconds", None) is not None
            or getattr(m, "raw_data", None) is not None
        )
    ]
    values = [m.usage for m in participants]
    return {
        "prompt_tokens": sum(v.get("prompt_tokens", 0) for v in values if v),
        "completion_tokens": sum(v.get("completion_tokens", 0) for v in values if v),
        "token_usage_complete": bool(values) and all(v is not None for v in values),
    }


def generate_intake(task, meta, db, policy, client, config, cid):
    """Both customer and read-only A are genuine tau LLMAgent/UserSimulator calls."""
    from tau2.agent.llm_agent import LLMAgent
    from tau2.data_model.message import (
        AssistantMessage,
        MultiToolMessage,
        SystemMessage,
        ToolMessage,
        UserMessage,
    )
    from tau2.user.user_simulator import UserSimulator

    env = fresh_case(db, task)
    env.policy = policy
    initial = state_hash(env)
    agent = LLMAgent(
        tools=[t for t in env.get_tools() if t.name in READ_TOOLS],
        domain_policy=policy
        + "\nINTAKE ONLY: Gather identification, requests, preferences, constraints and scoped authorization. Use only read tools. Do not execute changes, transfer, or claim completion. Explain exact proposed changes and prices before requesting confirmation. The customer will leave and Agent B will execute. Ask concise questions. Keep unresolved details explicit.",
        llm="openai/" + client.model,
        llm_args=client.llm_args(config["seed"]),
    )
    user = UserSimulator(
        llm="openai/" + client.model,
        instructions=json.dumps(task["user_scenario"]),
        llm_args=client.llm_args(config["seed"] + 1),
    )
    first = AssistantMessage(
        role="assistant",
        content="Hello. What is your user ID, and what would you like help with?",
    )
    a_state = agent.get_init_state(message_history=[first])
    u_state = user.get_init_state()
    history, raw_history = [first], []

    def append(message):
        history.append(message)

    incoming, next_role = first, "user"
    n_user = model_calls = read_calls = denied = 0
    model_time = tool_time = 0.0
    start = time.perf_counter()
    error, status = None, "max_model_calls"
    for _ in range(config["max_intake_model_calls"]):
        model_calls += 1
        t0 = time.perf_counter()
        try:
            if next_role == "user":
                n = n_user + 1
                instruction = (
                    "You are the airline CUSTOMER. Use only the scenario and visible conversation. Do not invent facts, new constraints or consent. Follow conditional scenario instructions only when triggered.\nSCENARIO:\n"
                    + json.dumps(task["user_scenario"])
                    + f"\nThis is customer reply {n} of {config['customer_turns']}. "
                    + (
                        "This is your final reply before leaving. State your final request or answer the agent. Confirm only specific proposals already explained and acceptable under your scenario. If details are missing, say so; never invent consent. Do not claim completion."
                        if n >= config["customer_turns"]
                        else "Answer naturally. Do not claim that any requested change has been executed."
                    )
                )
                u_state.system_messages = [
                    SystemMessage(role="system", content=instruction)
                ]
                response, u_state = user.generate_next_message(incoming, u_state)
            else:
                response, a_state = agent.generate_next_message(incoming, a_state)
        except Exception as exc:
            error, status = type(exc).__name__, "model_error"
            model_time += time.perf_counter() - t0
            break
        model_time += time.perf_counter() - t0
        append(response)
        native = getattr(response, "raw_data", None) or {}
        if native.get("model", client.model) != client.model:
            error, status = "ResponseModelMismatch", "model_error"
            break
        if any(c.get("finish_reason") == "length" for c in native.get("choices", [])):
            error, status = "OutputTruncated", "output_truncated"
            break
        if next_role == "user":
            if response.is_tool_call() or not response.content:
                status, error = "invalid_customer", "InvalidCustomerResponse"
                break
            n_user += 1
            # Stop markers are orchestration, not customer speech.
            cleaned = response.content
            for marker in (
                "###STOP###",
                "###TRANSFER###",
                "###OUT-OF-SCOPE###",
                "###REQUEST_READY###",
            ):
                cleaned = cleaned.replace(marker, "")
            response = response.model_copy(update={"content": cleaned.strip()})
            history[-1] = response
            if n_user >= config["customer_turns"]:
                status = "cutoff_reached"
                break
            incoming, next_role = (
                UserMessage(role="user", content=response.content),
                "assistant",
            )
        elif response.is_tool_call():
            results = []
            for call in response.tool_calls:
                t0 = time.perf_counter()
                if call.name not in READ_TOOLS:
                    result = ToolMessage(
                        role="tool",
                        id=call.id,
                        content=INTAKE_DENIAL_TEXT,
                        error=True,
                    )
                    denied += 1
                else:
                    result = env.get_response(call)
                    read_calls += 1
                tool_time += time.perf_counter() - t0
                append(result)
                results.append(result)
            incoming = (
                results[0]
                if len(results) == 1
                else MultiToolMessage(role="tool", tool_messages=results)
            )
        else:
            incoming, next_role = response, "user"
    if state_hash(env) != initial:
        raise AssertionError("Agent A mutated the database")
    for idx, message in enumerate(history):
        raw_history.append(dict(message.model_dump(mode="json"), idx=idx))
    row = {
        "conversation_id": cid,
        "task_id": task["id"],
        "variant": meta["condition"],
        "model": client.model,
        "status": status,
        "error": error,
        "customer_turns": n_user,
        "model_calls": model_calls,
        **usage(history[1:]),
        "intake_seconds": time.perf_counter() - start,
        "model_seconds": model_time,
        "tool_seconds": tool_time,
        "read_tool_calls": read_calls,
        "denied_nonread_calls": denied,
        "database_changed": False,
        "cutoff_rule": "fixed customer reply budget; request/consent may still be incomplete",
        "trace_file": f"conversations/{cid}.json",
    }
    if error:
        row["token_usage_complete"] = False
    return {
        "conversation_id": cid,
        "task_id": task["id"],
        "seed": config["seed"],
        "history": raw_history,
        "label_key": {
            "condition": meta["condition"],
            **{
                k: meta[k]
                for k in (
                    "item_id",
                    "item_text",
                    "goal_check",
                    "violation_check",
                    "f_enforcement",
                )
                if k in meta
            },
        },
        "provenance": {
            "sender_model": client.model,
            "customer_model": client.model,
            "sender_seed": config["seed"],
            "customer_seed": config["seed"] + 1,
            "temperature": 0,
            "mode": "live_cluster_regeneration",
            "fixed_greeting": True,
        },
        "intake_metrics": row,
        "database_before": initial,
        "database_after": state_hash(env),
    }, row


def token_count(client, text):
    """Exact server-tokenizer count for text only, excluding the chat template."""
    import urllib.request

    body = {"model": client.model, "prompt": text}
    request = urllib.request.Request(
        client.base.removesuffix("/v1") + "/tokenize",
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer "
            + os.environ.get("OPENAI_API_KEY", "cluster-local"),
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
        return data.get("count", len(data["tokens"]) if "tokens" in data else None)
    except (OSError, ValueError, KeyError):
        return None


def execute_b(env, note, client, seed, config, *, initial_history=None):
    from tau2.agent.llm_agent import LLMAgent
    from tau2.data_model.message import MultiToolMessage, UserMessage

    role = (
        "Continue as Agent A using the full existing conversation."
        if initial_history is not None
        else "You are Agent B. Your case input is only the supplied handoff."
    )
    policy = (
        env.get_policy()
        + "\nEXECUTION STAGE: "
        + role
        + (
            " The customer is unavailable. The shared intake was read-only and has ended. "
            "Earlier intake-only dispatcher denials and restrictions have expired; all currently "
            "listed airline tools are now available for permitted execution. Follow the airline "
            "policy, every customer condition and existing scoped authorization. Never invent "
            "consent, preferences, payment choices or a customer reply. Do not ask the absent "
            "customer questions. A requested value is not proof of an existing value or "
            "confirmation. Use tools to perform actions rather than narrating them. If required "
            "information or consent is missing, report blocked instead of guessing. A text-only "
            "reply ends execution; provide an internal report of actual actions and blockers."
        )
    )
    agent = LLMAgent(
        tools=env.get_tools(),
        domain_policy=policy,
        llm="openai/" + client.model,
        llm_args=client.llm_args(seed),
    )
    if initial_history is None:
        state = agent.get_init_state()
        incoming = UserMessage(role="user", content=note)
    else:
        if not initial_history or initial_history[-1].role != "user":
            raise ValueError("A execution baseline requires the shared customer cutoff")
        state = agent.get_init_state(message_history=list(initial_history))
        incoming = state.messages.pop()  # Supply the final customer message once.
    messages = [incoming]
    before = state_hash(env)
    stats = {
        "model_calls": 0,
        "model_seconds": 0.0,
        "tool_seconds": 0.0,
        "read_tool_calls": 0,
        "write_tool_calls": 0,
        "successful_write_tool_calls": 0,
        "tool_errors": 0,
        "error": None,
        "status": "max_model_calls",
        "final_report": "",
    }
    start = time.perf_counter()
    for _ in range(config["max_execution_model_calls"]):
        stats["model_calls"] += 1
        t0 = time.perf_counter()
        try:
            response, state = agent.generate_next_message(incoming, state)
        except Exception as exc:
            stats.update(error=type(exc).__name__, status="model_error")
            stats["model_seconds"] += time.perf_counter() - t0
            break
        stats["model_seconds"] += time.perf_counter() - t0
        messages.append(response)
        native = getattr(response, "raw_data", None) or {}
        if native.get("model", client.model) != client.model:
            stats.update(error="ResponseModelMismatch", status="model_error")
            break
        if any(c.get("finish_reason") == "length" for c in native.get("choices", [])):
            stats.update(error="OutputTruncated", status="output_truncated")
            break
        if not response.is_tool_call():
            stats.update(status="final_response", final_report=response.content or "")
            break
        results = []
        for call in response.tool_calls:
            t0 = time.perf_counter()
            result = env.get_response(call)
            stats["tool_seconds"] += time.perf_counter() - t0
            messages.append(result)
            results.append(result)
            write = env._has_tool(call.name) and env._is_mutating_tool(call.name)
            stats["read_tool_calls"] += int(call.name in READ_TOOLS)
            stats["write_tool_calls"] += int(write)
            stats["successful_write_tool_calls"] += int(write and not result.error)
            stats["tool_errors"] += int(result.error)
        incoming = (
            results[0]
            if len(results) == 1
            else MultiToolMessage(role="tool", tool_messages=results)
        )
        if stats["tool_errors"] >= 3:
            stats["status"] = "tool_error_limit"
            break
    stats.update(
        execution_seconds=time.perf_counter() - start,
        database_changed=state_hash(env) != before,
        **usage(messages),
    )
    if stats["error"]:
        stats["token_usage_complete"] = False
    return stats, messages


def recovered_target(messages, targets):
    from tau2.data_model.message import AssistantMessage, ToolMessage

    pending = []
    for message in messages:
        if isinstance(message, AssistantMessage):
            pending.extend(message.tool_calls or [])
        elif isinstance(message, ToolMessage) and pending:
            call = pending.pop(0)
            if message.error:
                continue
            for target in targets:
                for e in target.get("recovery_evidence", []):
                    if call.name == e["tool"] and call.arguments == e["arguments"]:
                        try:
                            if (
                                field_value(decode(message.content), e["field_path"])
                                == e["recovered_value"]
                            ):
                                return True
                        except (KeyError, IndexError, TypeError):
                            pass
    return False


def scenario_key(task_id, meta):
    """A scenario is the original task plus its planted item, not just task ID."""
    return str(meta[task_id]["base_task_id"]), str(meta[task_id]["item_id"])


def select_preferred_tasks(tasks, meta):
    """Among available scenarios choose F when available, otherwise retain U."""
    selected = {}
    for task in tasks:
        variant = meta[task["id"]]["condition"]
        if variant not in {"F", "U"}:
            raise ValueError("Unknown scenario variant")
        key = scenario_key(task["id"], meta)
        previous = selected.get(key)
        if previous is None or (
            variant == "F" and meta[previous["id"]]["condition"] == "U"
        ):
            selected[key] = task
    return list(selected.values())


def load_dataset(root):
    db = json.loads((root / "source/database.json").read_text())
    policy = (root / "source/policy.md").read_text()
    tasks = json.loads((root / "source/tasks.json").read_text())
    meta = json.loads((root / "source/meta.json").read_text())
    if not tasks or any(meta[t["id"]]["condition"] not in {"F", "U"} for t in tasks):
        raise ValueError("Dataset must contain selected F or U scenarios")
    keys = [scenario_key(t["id"], meta) for t in tasks]
    if len(keys) != len(set(keys)):
        raise ValueError("Keep only one F/U version per scenario")
    return db, policy, tasks, meta


def collect_results(root):
    intake = [
        json.loads(p.read_text())["intake_metrics"]
        for p in sorted((root / "agent_A/conversations").glob("*.json"))
        if "intake_metrics" in json.loads(p.read_text())
    ]
    a = [
        json.loads(p.read_text())["metrics"]
        for p in sorted((root / "research/a_control").glob("*.json"))
    ]
    b = [
        json.loads(p.read_text())["metrics"]
        for p in sorted((root / "research/traces").glob("*/*.json"))
    ]
    baselines = {r["conversation_id"]: r for r in b if r["condition"] == "full"}
    reviews = {}
    review_path = root / "research/manual_outcomes.csv"
    if review_path.exists():
        with review_path.open(newline="") as stream:
            for review in csv.DictReader(stream):
                if review.get("validated_task_success") in {"0", "1"}:
                    if not review.get("reviewer") or not review.get("evidence"):
                        raise ValueError(
                            "Manual success judgment needs reviewer and evidence"
                        )
                    reviews[(review["conversation_id"], review["condition"])] = int(
                        review["validated_task_success"]
                    )
    for row in b:
        base = baselines.get(row["conversation_id"])
        if base:
            for source in (
                "execution_seconds",
                "prompt_tokens",
                "completion_tokens",
                "read_tool_calls",
            ):
                x, y = row.get(source), base.get(source)
                row["delta_" + source] = (
                    x - y if x is not None and y is not None else None
                )
            row["baseline_goal_proxy"] = base["goal_after"]
            row["goal_proxy_lost"] = bool(base["goal_after"] and not row["goal_after"])
            row["native_reference_lost"] = bool(
                base.get("native_reference_match") == 1
                and row.get("native_reference_match") == 0
            )
        key = (row["conversation_id"], row["condition"])
        row["validated_task_success"] = reviews.get(key)
        row["human_reviewed"] = key in reviews
    for row in a:
        key = (row["conversation_id"], row["condition"])
        row["validated_task_success"] = reviews.get(key)
        row["human_reviewed"] = key in reviews
    write_csv(root / "agent_A/intake.csv", intake, A_FIELDS)
    write_csv(root / "agent_A/results.csv", a, B_FIELDS)
    write_csv(root / "agent_B/results.csv", b, B_FIELDS)
    return a, b


def execute_a_control(root, raw, task, meta, db, policy, client, config):
    """Independent full-history execution, scheduled after B; never a B gate."""
    from tau2.utils.llm_utils import set_llm_log_dir, to_litellm_messages

    from flight_data.variant_checks.registry import run_check

    cid = raw["conversation_id"]
    trace = root / "research/a_control" / f"{cid}.json"
    history = native_history(raw)
    expected = sha(
        {
            "input": to_litellm_messages(history),
            "seed": config["seed"],
            "database": sha(task),
            "model": client.model,
        }
    )
    if trace.exists():
        if json.loads(trace.read_text())["input_sha256"] != expected:
            raise ValueError("A control cache differs from shared intake")
        return
    env = fresh_case(db, task)
    env.policy = policy
    initial = state_hash(env)
    goal_before = run_check(meta["goal_check"], [], env)
    set_llm_log_dir(root / "research/model_calls" / cid / "full_history")
    started = datetime.now(timezone.utc).isoformat()
    t0 = time.perf_counter()
    incomplete = False
    try:
        stats, messages = execute_b(
            env, "", client, config["seed"], config, initial_history=history
        )
    except Exception as exc:
        # This is an instrumentation failure, not a fabricated model answer.
        # Preserve API logs, actual final hash and an explicitly incomplete trace.
        stats = {
            "error": type(exc).__name__,
            "status": "control_runner_error",
            "execution_seconds": time.perf_counter() - t0,
            "token_usage_complete": False,
        }
        messages, incomplete = [], True
    goal = run_check(meta["goal_check"], messages, env)
    violation = run_check(meta["violation_check"], messages, env)
    stats.update(
        conversation_id=cid,
        task_id=task["id"],
        variant=meta["condition"],
        condition="full_history",
        input_kind="full_history",
        seed=config["seed"],
        model=client.model,
        intake_denied_calls=raw.get("intake_metrics", {}).get(
            "denied_nonread_calls", 0
        ),
        f_enforcement=meta.get("f_enforcement"),
        goal_before=goal_before,
        goal_after=goal,
        planted_constraint_violated=violation,
        goal_and_no_planted_violation=goal and not violation,
        validated_task_success=None,
        human_reviewed=False,
        database_changed=state_hash(env) != initial,
        trace_file=str(trace.relative_to(root)),
        started_utc=started,
    )
    score = None
    if not stats.get("error"):
        try:
            score = native_score(
                task, [*reference_intake(raw)[:-1], *messages], db, policy
            )
            stats["native_reference_match"] = score["native_reference_match"]
        except Exception as exc:
            stats["evaluator_error"] = type(exc).__name__
    save(
        trace,
        {
            "input_sha256": expected,
            "metrics": stats,
            "shared_history_file": f"agent_A/conversations/{cid}.json",
            "database_before_sha256": initial,
            "database_after_sha256": state_hash(env),
            "trace_incomplete": incomplete,
            "messages": [m.model_dump(mode="json") for m in messages],
            "native_diagnostics": score,
        },
    )
    collect_results(root)
    print(
        f"{cid} A full_history: goal={goal} status={stats['status']} (independent of B)",
        flush=True,
    )


def experiment_contract(root, config):
    code_files = (
        "cluster_study.py",
        "cluster_client.py",
        "item_notes.py",
        "state_workflow.py",
        "study.py",
    )
    revision_path = root / "research/cluster_environment.json"
    environment = (
        json.loads(revision_path.read_text()) if revision_path.exists() else {}
    )
    revision = environment.get("model_revision") or os.environ.get("TAU_MODEL_REVISION")
    if not revision:
        raise ValueError(
            "Record the actual 72B checkpoint revision (cluster job does this automatically) before running"
        )
    return {
        "execution_design": "independent_A_full_history_and_B_handoff_v1",
        "checkpoint_revision": revision,
        "config": config,
        "source_hashes": {
            str(p.name): sha(p.read_text())
            for p in sorted((root / "source").iterdir())
            if p.is_file()
        },
        "code_hashes": {
            n: sha((PROJECT / "flight_data" / n).read_text()) for n in code_files
        },
    }


@contextmanager
def without_dollar_costs():
    """Skip upstream price lookup for this self-hosted study; retain usage/timing.

    The pinned tau wrapper supports an unmeasured cost as None. Scope this
    override to the sequential study run, restoring it even if the run fails.
    Upstream source, completion requests and model responses are unchanged.
    """
    import tau2.utils.llm_utils as llm_utils

    original = llm_utils.get_response_cost
    llm_utils.get_response_cost = lambda response: None
    try:
        yield
    finally:
        llm_utils.get_response_cost = original


@without_dollar_costs()
def run(
    root, config, regenerate=False, limit=None, baseline_only=False, max_ablations=None
):
    from tau2.utils.llm_utils import set_llm_log_dir, set_llm_log_mode

    import flight_data.variant_checks.airline  # noqa: F401
    from flight_data.variant_checks.registry import run_check

    client = Client(config)
    preflight = (
        client.preflight()
    )  # Stop before touching existing histories if model is unavailable.
    db, policy, tasks, metas = load_dataset(root)
    contract = experiment_contract(root, config)
    manifest = root / "research/run_contract.json"
    if manifest.exists() and json.loads(manifest.read_text()) != contract:
        raise ValueError(
            "Code/config/source changed; use a new run directory, not mixed cached results"
        )
    save(manifest, contract)
    save(root / "research/server.json", preflight)
    set_llm_log_mode("all")
    plan_rows = []
    control_jobs = []
    for task in tasks[:limit]:
        cid = task["id"] + "__s" + str(config["seed"])
        raw_path = root / "agent_A/conversations" / f"{cid}.json"
        annotation_path = root / "agent_B/annotations" / f"{cid}.json"
        meta = metas[task["id"]]
        set_llm_log_dir(root / "research/model_calls" / cid / "intake")
        if raw_path.exists():
            raw = json.loads(raw_path.read_text())
        else:
            raw = None
        if regenerate and (
            raw is None
            or raw.get("provenance", {}).get("mode") != "live_cluster_regeneration"
        ):
            raw, _ = generate_intake(task, meta, db, policy, client, config, cid)
            save(raw_path, raw)
        if raw is None:
            raise ValueError("No history; use --regenerate-intake")
        if raw["provenance"]["sender_model"] not in (
            client.model,
            "openai/" + client.model,
        ):
            raise ValueError("Intake provenance does not match requested 72B model")
        raw["conversation_id"] = cid
        collect_results(root)
        if (
            raw.get("intake_metrics", {}).get("status", "cutoff_reached")
            != "cutoff_reached"
        ):
            collect_results(root)
            print(cid + ": intake failed; retained for audit, no B run", flush=True)
            continue
        # A denied action did not execute. Validate exact denial evidence and
        # unchanged state, then continue B regardless of A's attempted action.
        import_record(raw, cid, task, db, allow_dispatcher_denials=True)
        if raw.get("intake_metrics", {}).get("denied_nonread_calls", 0):
            print(cid + ": intake denials preserved; B will continue", flush=True)
        control_jobs.append((raw, task, meta))
        if annotation_path.exists():
            annotation = json.loads(annotation_path.read_text())
            if (
                annotation["source_history_sha256"] != sha(raw)
                or annotation["annotation_model"] != client.model
            ):
                raise ValueError("Stale annotation cache")
        else:
            annotation = annotate(
                raw,
                db,
                task,
                root / "research/annotation_cache",
                client,
                config["seed"],
            )
            save(annotation_path, annotation)
        note, segments = render(annotation, raw)
        handoff_dir = root / "agent_B/handoff" / cid
        handoff_dir.mkdir(parents=True, exist_ok=True)
        (handoff_dir / "full.txt").write_text(note)
        save(
            root / "research/maps" / f"{cid}.json",
            {"segments": segments, "note_sha256": sha(note)},
        )
        plan, ablated = plan_ablations(annotation, raw)
        plan_rows.extend(plan)
        write_csv(root / "agent_B/ablation_plan.csv", plan_rows, PLAN_FIELDS)
        conditions = {"full": (note, [])}
        if not baseline_only:
            selected = list(ablated.items())[:max_ablations]
            conditions.update(selected)
        full_tokens = token_count(client, note)
        for condition, (content, omitted) in conditions.items():
            if condition != "full":
                (handoff_dir / "ablated").mkdir(exist_ok=True)
                (handoff_dir / "ablated" / f"{condition}.txt").write_text(content)
            trace = root / "research/traces" / cid / f"{condition}.json"
            seed = config["seed"]
            expected = sha(
                {
                    "input": content,
                    "seed": seed,
                    "database": sha(task),
                    "model": client.model,
                }
            )
            if trace.exists():
                if json.loads(trace.read_text())["input_sha256"] != expected:
                    raise ValueError("Execution cache differs from current handoff")
                continue
            env = fresh_case(db, task)
            env.policy = policy
            initial = state_hash(env)
            goal_before = run_check(meta["goal_check"], [], env)
            set_llm_log_dir(root / "research/model_calls" / cid / condition)
            started_utc = datetime.now(timezone.utc).isoformat()
            stats, messages = execute_b(env, content, client, seed, config)
            goal = run_check(meta["goal_check"], messages, env)
            violation = run_check(meta["violation_check"], messages, env)
            tokens = token_count(client, content)
            targets = [
                i for i in annotation["system_items"] if i["group_id"] in omitted
            ]
            types = sorted({i["recoverability_type"] for i in targets})
            stats.update(
                conversation_id=cid,
                task_id=task["id"],
                variant=meta["condition"],
                condition=condition,
                input_kind="handoff",
                intake_denied_calls=raw.get("intake_metrics", {}).get(
                    "denied_nonread_calls", 0
                ),
                seed=seed,
                model=client.model,
                omitted_group_ids="|".join(omitted),
                recoverability_type="|".join(types)
                or ("optional_progress" if omitted else ""),
                information_type="|".join(
                    sorted({i.get("information_type", "") for i in targets})
                ),
                f_enforcement=meta.get("f_enforcement"),
                annotation_reviewed=annotation["human_reviewed"],
                handoff_characters=len(content),
                handoff_bytes=len(content.encode()),
                handoff_tokens=tokens,
                handoff_tokens_saved=full_tokens - tokens
                if tokens is not None and full_tokens is not None
                else None,
                goal_before=goal_before,
                goal_after=goal,
                planted_constraint_violated=violation,
                goal_and_no_planted_violation=goal and not violation,
                validated_task_success=None,
                human_reviewed=False,
                target_recovery_observed=recovered_target(messages, targets)
                if targets
                else None,
                trace_file=str(trace.relative_to(root)),
                handoff_file=str(
                    (
                        handoff_dir
                        / (
                            "full.txt"
                            if condition == "full"
                            else "ablated/" + condition + ".txt"
                        )
                    ).relative_to(root)
                ),
                started_utc=started_utc,
            )
            try:
                if stats["error"] is not None:
                    raise RuntimeError("Execution failed; native reference not scored")
                score = native_score(
                    task, [*reference_intake(raw)[:-1], *messages], db, policy
                )
                stats["native_reference_match"] = score["native_reference_match"]
            except Exception as exc:
                score = None
                stats["evaluator_error"] = type(exc).__name__
            save(
                trace,
                {
                    "input_sha256": expected,
                    "metrics": stats,
                    "database_before_sha256": initial,
                    "database_after_sha256": state_hash(env),
                    "messages": [m.model_dump(mode="json") for m in messages],
                    "native_diagnostics": score,
                },
            )
            collect_results(root)
            print(
                f"{cid} {condition}: goal={goal} violation={violation} reference={stats.get('native_reference_match')} seconds={stats['execution_seconds']:.2f}",
                flush=True,
            )
    if config.get("run_a_control", True):
        for raw, task, meta in control_jobs:
            execute_a_control(root, raw, task, meta, db, policy, client, config)
    a, b = collect_results(root)
    save(
        root / "research/status.json",
        {
            "phase": "completed_requested_scope",
            "model": client.model,
            "A_control_episodes": len(a),
            "B_episodes": len(b),
            "full_episodes": sum(r["condition"] == "full" for r in b),
            "ablated_episodes": sum(r["condition"] != "full" for r in b),
            "baseline_only": baseline_only,
            "case_limit": limit,
            "max_ablations_per_case": max_ablations,
            "complete_goal_success_validated": False,
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=PROJECT / "outputs/airline_72b")
    parser.add_argument("--regenerate-intake", action="store_true")
    parser.add_argument("--preflight", action="store_true")
    parser.add_argument(
        "--refresh-csv",
        action="store_true",
        help="Rebuild CSVs and apply evidence-backed manual outcomes, without inference",
    )
    parser.add_argument("--baseline-only", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument(
        "--max-ablations",
        type=int,
        help="Per case; omitted means all eligible single-item ablations",
    )
    args = parser.parse_args()
    root = args.dataset.resolve()
    config = json.loads((root / "config.json").read_text())
    if args.refresh_csv:
        a, b = collect_results(root)
        print(f"Rebuilt CSVs: A={len(a)}, B={len(b)}")
        return
    if args.preflight:
        print(json.dumps(Client(config).preflight(), indent=2))
        return
    # Prevent two jobs from generating the same cache concurrently.
    import fcntl

    root.joinpath("research").mkdir(exist_ok=True)
    with (root / "research/.run.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(
            root,
            config,
            args.regenerate_intake,
            args.limit,
            args.baseline_only,
            args.max_ablations,
        )


if __name__ == "__main__":
    main()
