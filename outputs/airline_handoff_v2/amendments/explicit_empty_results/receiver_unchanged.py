"""Run a fresh Agent B from an external handoff and score with tau evaluators.

This custom customer-absent harness does not use airline solo_mode=True. The
airline environment remains normal; the loop simply has no user participant.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

from flight_data.generate import (
    PROJECT,
    digest,
    make_environment,
    state_hash,
)
from flight_data.validate import validate


def full_history_payload(record: dict, trace: list[dict]) -> dict:
    """Build a transcript baseline, including only visible history/read results."""
    parts = []
    for message in record["messages"]:
        parts.append(f"{message['role']}: {message['content']}")
        for event in trace:
            if event["after_message_id"] == message["id"]:
                parts.append(
                    f"Agent A tool: {event['call']['name']}({json.dumps(event['call']['arguments'])})"
                )
                parts.append(f"Tool result: {event['result']['content']}")
    return {
        "conversation_id": record["conversation_id"],
        "content": "\n".join(parts),
        "available_lookup_keys": {},
    }


def run_receiver(
    env,
    payload: dict,
    model: str,
    seed: int,
    api_base: str | None,
    max_calls: int = 40,
    temperature: float = 0.0,
    *,
    initial_history: list | None = None,
    accept_text_final: bool = False,
) -> dict:
    """Execute Agent B with only a handoff, policy, and tools; never call a user."""
    from tau2.agent.llm_agent import LLMAgent
    from tau2.data_model.message import MultiToolMessage, UserMessage

    if set(payload) - {"conversation_id", "content", "available_lookup_keys"}:
        raise ValueError(
            "Handoff envelope accepts only content and explicit lookup keys"
        )
    if not isinstance(payload.get("content"), str) or not payload["content"].strip():
        raise ValueError("Handoff content must be a non-empty string")
    keys = payload.get("available_lookup_keys", {})
    if not isinstance(keys, dict):
        raise ValueError("available_lookup_keys must be an explicit dictionary")
    instruction = (
        "\n\nYou are Agent B, the execution agent. Agent A only gathered information "
        "and performed read-only lookups; no booking changes have occurred. The "
        "customer has left. You receive only the supplied handoff and any explicit "
        "lookup keys; you cannot ask the customer for more information. You may "
        "use the environment tools to execute permitted actions. Respect every "
        "customer condition and the airline policy, including explicit confirmation "
        "of specific booking/modification details. Never invent consent, a preference, "
        "a payment choice, or a customer reply. If the handoff lacks required "
        "information or authorization, do not execute the affected write. Report "
        "blocked instead. Refuse requests that violate policy. Use one tool call "
        "at a time without accompanying text. When finished, output a single JSON "
        "object with status completed, blocked, or refused, and a report string. "
        "Any text response ends your run; do not narrate an action instead of "
        "calling its tool. This report is an internal outcome record, not a new "
        "conversation with the customer."
    )
    args = {"temperature": temperature, "seed": seed}
    if api_base:
        args["api_base"] = api_base
        if "127.0.0.1" in api_base or "localhost" in api_base:
            args.update(
                {
                    "max_tokens": 2048,
                    "timeout": 180,
                    "num_retries": 0,
                    "extra_body": {"reasoning_effort": "none"},
                }
            )
    if accept_text_final:
        role = (
            "Continue as Agent A using your existing conversation and tool history. "
            if initial_history is not None
            else "You are Agent B. Your only case input is the supplied handoff note. "
        )
        instruction = (
            "\n\nEXECUTION STAGE: "
            + role
            + "Intake is finished. No database changes occurred during intake. "
            "The customer has left and cannot reply. You now have all airline tools. "
            "IMPORTANT PHASE CHANGE: Earlier intake dispatcher denials and claims "
            "that only Agent B may act or transfer applied only during intake. "
            "Those restrictions have expired. In this execution stage BOTH continuing "
            "Agent A and fresh Agent B may execute actions and human transfers "
            "with the available tools, subject to the same airline policy. "
            "Follow the airline policy and the customer's conditions. Never invent "
            "consent, preferences, payment choices or customer replies. Required "
            "confirmation must already exist in the case history; otherwise do not "
            "perform the affected action. If a request violates policy, refuse it. "
            "Use tools to perform permitted actions, one call at a time without "
            "accompanying narration. Your final response is an internal report: "
            "state what actually happened, what remains unresolved and why. "
            "Plain English or JSON is accepted. A text-only response ends the run. "
            "Do not ask the absent customer questions or pretend to continue the chat."
        )
    if initial_history is not None and (
        not initial_history or not isinstance(initial_history[-1], UserMessage)
    ):
        raise ValueError("Continuation must end at the original customer cutoff")
    agent = LLMAgent(
        tools=env.get_tools(),
        domain_policy=env.get_policy() + instruction,
        llm=model,
        llm_args=args,
    )
    state = agent.get_init_state(message_history=initial_history or [])
    if initial_history is not None:
        # The final real customer turn is supplied once, not a new engagement.
        incoming = state.messages.pop()
    else:
        incoming = UserMessage(
            role="user",
            content=payload["content"]
            if accept_text_final
            else json.dumps(
                {"handoff": payload["content"], "available_lookup_keys": keys}
            ),
        )
    messages = [incoming]
    final_response = None
    termination = "max_model_calls"
    reported_status = None
    tool_calls = 0
    write_calls = 0
    successful_write_calls = 0
    database_before = state_hash(env)
    tool_errors = 0
    model_calls = 0
    error_type = None
    started = time.monotonic()
    for _ in range(max_calls):
        model_calls += 1
        try:
            response, state = agent.generate_next_message(incoming, state)
        except Exception as error:
            # Keep any already-executed actions/trace for auditing, without
            # copying provider exception strings that can contain credentials.
            termination = "model_error"
            error_type = type(error).__name__
            break
        if response.is_tool_call():
            # Preserve native narration and all calls; execute in emitted order.
            messages.append(response)
            results = []
            for call in response.tool_calls:
                result = env.get_response(call)
                results.append(result)
                messages.append(result)
                tool_calls += 1
                is_write = env._has_tool(call.name) and env._is_mutating_tool(call.name)
                write_calls += int(is_write)
                successful_write_calls += int(is_write and not result.error)
                tool_errors += int(result.error)
            incoming = (
                results[0]
                if len(results) == 1
                else MultiToolMessage(role="tool", tool_messages=results)
            )
            if tool_errors >= 3:
                termination = "tool_error_limit"
                break
        else:
            messages.append(response)
            final_response = response.content
            try:
                final = json.loads(response.content or "")
                if not isinstance(final, dict) or set(final) != {"status", "report"}:
                    raise ValueError("Expected status and report fields")
                if final["status"] not in {
                    "completed",
                    "blocked",
                    "refused",
                } or not isinstance(final["report"], str):
                    raise ValueError("Invalid final report")
                reported_status = final["status"]
                termination = "final_report"
            except (ValueError, TypeError):
                termination = (
                    "final_response"
                    if accept_text_final and (response.content or "").strip()
                    else "invalid_final_report"
                )
            break
    return {
        "messages": messages,
        "termination": termination,
        "reported_status": reported_status,
        "final_response": final_response,
        "tool_calls": tool_calls,
        "write_tool_calls": write_calls,
        "successful_write_tool_calls": successful_write_calls,
        "database_before": database_before,
        "database_changed": state_hash(env) != database_before,
        "tool_errors": tool_errors,
        "model_calls": model_calls,
        "duration_seconds": time.monotonic() - started,
        "database_after": state_hash(env),
        "customer_turns_after_handoff": 0,
        "error": error_type,
    }


def score_reference(task_data: dict, messages: list, db: dict, policy: str) -> dict:
    """Apply native tau environment/action/communication evaluators to B's run.

    Fresh environments are constructed per evaluator replay. Never pass a shared
    mutable DB object into the predicted and gold environments. Reject invalid
    gold reference actions before the native evaluator can skip their errors.
    """
    from tau2.data_model.tasks import RewardType, Task
    from tau2.environment.toolkit import get_tool_types
    from tau2.evaluator.evaluator_action import ActionEvaluator
    from tau2.evaluator.evaluator_communicate import CommunicateEvaluator
    from tau2.evaluator.evaluator_env import EnvironmentEvaluator

    task = Task.model_validate(task_data)
    if task.initial_state is not None or task.evaluation_criteria is None:
        raise ValueError(
            "Receiver scoring requires null initial_state and an upstream grader"
        )
    basis = set(task.evaluation_criteria.reward_basis)
    if basis - {
        RewardType.DB,
        RewardType.ENV_ASSERTION,
        RewardType.ACTION,
        RewardType.COMMUNICATE,
    }:
        raise ValueError("This harness does not implement LLM-judged reward components")

    def constructor(solo_mode=False):
        if solo_mode:
            raise ValueError(
                "Use normal airline environment, not unsupported solo mode"
            )
        result = make_environment(db)
        result.policy = policy
        return result

    gold = constructor()
    initial = state_hash(gold)
    for action in task.evaluation_criteria.actions or []:
        gold.make_tool_call(
            tool_name=action.name, requestor=action.requestor, **action.arguments
        )
    write_expected = state_hash(gold) != initial
    env_info = EnvironmentEvaluator.calculate_reward(
        environment_constructor=constructor,
        task=task,
        full_trajectory=messages,
        solo_mode=False,
        strict_replay=True,
    )
    comm_info = CommunicateEvaluator.calculate_reward(
        task=task, full_trajectory=messages
    )
    action_info = ActionEvaluator.calculate_reward(
        task=task, full_trajectory=messages, tool_types=get_tool_types(gold.tools)
    )
    reward = 1.0
    if basis & {RewardType.DB, RewardType.ENV_ASSERTION}:
        reward *= env_info.reward
    if RewardType.COMMUNICATE in basis:
        reward *= comm_info.reward
    if RewardType.ACTION in basis:
        reward *= action_info.reward
    return {
        "reference_reward": reward,
        "reference_success": int(abs(reward - 1.0) < 1e-6),
        "reference_requires_db_change": write_expected,
        "reward_basis": [b.value for b in task.evaluation_criteria.reward_basis],
        "environment": env_info.model_dump(mode="json"),
        "communication": comm_info.model_dump(mode="json"),
        "action_diagnostics": action_info.model_dump(mode="json"),
    }


def summarize(rows: list[dict]) -> dict:
    """Report diagnostic and manually eligible success rates with denominators."""
    reference = [
        r["reference_success"] for r in rows if r.get("reference_success") is not None
    ]
    eligible = [r["task_success"] for r in rows if r.get("task_success") is not None]
    valid = [r for r in rows if r.get("reference_success") is not None]
    by_task = {}
    for row in rows:
        if row.get("task_success") is not None:
            by_task.setdefault(row["conversation_id"], []).append(row["task_success"])
    pass_ks = {}
    if by_task:
        for k in range(1, min(map(len, by_task.values())) + 1):
            values = [
                math.comb(sum(v), k) / math.comb(len(v), k) for v in by_task.values()
            ]
            pass_ks[str(k)] = sum(values) / len(values)
    return {
        "episodes": len(rows),
        "scored_reference_episodes": len(reference),
        "evaluator_or_runtime_errors": sum(r.get("error") is not None for r in rows),
        "reference_success_rate_diagnostic": sum(reference) / len(reference)
        if reference
        else None,
        "reviewed_task_success_rate": sum(eligible) / len(eligible)
        if eligible
        else None,
        "reviewed_task_success_denominator": len(eligible),
        "reviewed_task_pass_power_k": pass_ks,
        "mean_receiver_tool_calls": sum(r["tool_calls"] for r in valid) / len(valid)
        if valid
        else None,
        "mean_receiver_write_calls": sum(r["write_tool_calls"] for r in valid)
        / len(valid)
        if valid
        else None,
        "reported_blocked_episodes": sum(
            r.get("reported_status") == "blocked" for r in rows
        ),
        "constraint_violation_rate": None,
        "silent_failure_rate": None,
        "metric_scope": "Custom customer-absent harness. Reference score alone is not policy/constraint correctness. Constraint metrics need separate validated checkers; null is not zero.",
    }


def execute(options: argparse.Namespace) -> None:
    """Run repeatable receiver trials on a frozen intake dataset and handoffs."""
    from dotenv import load_dotenv

    load_dotenv(PROJECT / "tau2-bench/.env", override=False)
    if options.output.exists():
        raise ValueError("Choose a new receiver output directory")
    records = list(
        map(
            json.loads,
            (options.dataset / "conversations.jsonl").read_text().splitlines(),
        )
    )
    validate(options.dataset, expected_count=len(records), replay=True)
    if (
        any(r["generation"]["mode"] != "live" for r in records)
        and not options.allow_scripted_pilot
    ):
        raise ValueError(
            "This dataset is scripted pilot data; use live generation for research, or explicitly --allow-scripted-pilot for plumbing checks"
        )
    if options.trials < 1 or options.max_model_calls < 1:
        raise ValueError("Trials and max model calls must be positive")
    if options.full_history:
        payloads = {
            r["conversation_id"]: full_history_payload(
                r,
                json.loads(
                    (
                        options.dataset / "tool_traces" / f"{r['conversation_id']}.json"
                    ).read_text()
                ),
            )
            for r in records
        }
    else:
        entries = list(map(json.loads, options.handoffs.read_text().splitlines()))
        payloads = {p["conversation_id"]: p for p in entries}
        if len(payloads) != len(entries):
            raise ValueError("Duplicate handoff conversation IDs")
        if set(payloads) != {r["conversation_id"] for r in records}:
            raise ValueError(
                "Provide exactly one handoff for every dataset conversation"
            )
    reviews = {}
    if options.eligibility:
        entries = list(map(json.loads, options.eligibility.read_text().splitlines()))
        reviews = {entry["conversation_id"]: entry for entry in entries}
        if len(reviews) != len(entries) or set(reviews) - set(payloads):
            raise ValueError(
                "Eligibility IDs must be unique and belong to this dataset"
            )
    db = json.loads((options.dataset / "source/airline_db.json").read_text())
    policy = (options.dataset / "source/airline_policy.md").read_text()
    tasks = {
        t["id"]: t
        for t in json.loads(
            (options.dataset / "source/selected_source_tasks.json").read_text()
        )
    }
    options.output.mkdir(parents=True)
    rows = []
    for record in records:
        cid = record["conversation_id"]
        review = reviews.get(cid, {})
        eligible = (
            record["generation"]["mode"] == "live"
            and review.get("reference_compatible") is True
            and review.get("customer_absent_ready") is True
            and bool(review.get("rationale", "").strip())
        )
        for trial in range(options.trials):
            env = make_environment(db)
            env.policy = policy
            if state_hash(env) != record["database_after"]:
                raise ValueError("B must start from the same frozen A database state")
            row = {
                "conversation_id": cid,
                "source_task_id": record["source_task_id"],
                "condition": options.condition,
                "trial": trial,
                "seed": options.seed + trial,
                "reference_success": None,
                "task_success": None,
                "error": None,
            }
            serialized = []
            from tau2.utils.llm_utils import set_llm_log_dir, set_llm_log_mode

            set_llm_log_dir(options.output / "model_calls" / f"{cid}_trial_{trial:02d}")
            set_llm_log_mode("all")
            try:
                result = run_receiver(
                    env,
                    payloads[cid],
                    options.model,
                    options.seed + trial,
                    options.api_base,
                    options.max_model_calls,
                    options.temperature,
                )
                trajectory = result.pop("messages")
                serialized = [m.model_dump(mode="json") for m in trajectory]
                row.update(result)
                if row["error"] is None:
                    score = score_reference(
                        tasks[record["source_task_id"]], trajectory, db, policy
                    )
                    runtime_ok = result["termination"] == "final_report"
                    score["runtime_qualified_reference_success"] = score[
                        "reference_success"
                    ] * int(runtime_ok)
                    row.update(score)
                    row["task_success"] = (
                        score["runtime_qualified_reference_success"]
                        if eligible
                        else None
                    )
            except Exception as error:
                # Preserve an episode as an error, never substitute a success or
                # silently switch to scripted/model-free receiver behavior.
                row["error"] = type(error).__name__
            (options.output / f"{cid}_trial_{trial:02d}.json").write_text(
                json.dumps(
                    {
                        "model": options.model,
                        "payload_sha256": digest(payloads[cid]),
                        "receiver_messages": serialized,
                        "metrics": row,
                    },
                    indent=2,
                )
                + "\n"
            )
            rows.append(row)
            with (options.output / "episodes.jsonl").open("a") as stream:
                stream.write(json.dumps(row) + "\n")
            print(
                f"{cid} trial {trial}: reference={row['reference_success']} reviewed_success={row['task_success']} error={row['error']}",
                flush=True,
            )
    (options.output / "summary.json").write_text(
        json.dumps(summarize(rows), indent=2) + "\n"
    )
    (options.output / "run_config.json").write_text(
        json.dumps(
            {
                "model": options.model,
                "condition": options.condition,
                "trials": options.trials,
                "seed": options.seed,
                "temperature": options.temperature,
                "customer_present": False,
                "dataset_manifest_sha256": digest(
                    json.loads((options.dataset / "manifest.json").read_text())
                ),
            },
            indent=2,
        )
        + "\n"
    )


def main() -> None:
    """Run an external handoff condition or a full-history receiver baseline."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--handoffs", type=Path)
    inputs.add_argument("--full-history", action="store_true")
    parser.add_argument("--model", required=True)
    parser.add_argument("--api-base")
    parser.add_argument("--condition", required=True)
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-model-calls", type=int, default=40)
    parser.add_argument(
        "--eligibility",
        type=Path,
        help="Research-side manual reference/authorization review; never given to B",
    )
    parser.add_argument("--allow-scripted-pilot", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    execute(parser.parse_args())


if __name__ == "__main__":
    main()
