"""Summarize actual artifacts, keeping native scores and machine reviews separate."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def report(dataset: Path) -> dict:
    records = [
        json.loads(s)
        for s in (dataset / "conversations.jsonl").read_text().splitlines()
    ]
    annotations = [
        json.loads(s)
        for s in (dataset / "annotations/customer_items.jsonl").read_text().splitlines()
    ]
    reviews = [
        json.loads(s)
        for s in (dataset / "outcome_reviews/reviews.jsonl").read_text().splitlines()
    ]
    episodes = [
        json.loads(
            (dataset / "receiver" / f"{r['conversation_id']}_trial_00.json").read_text()
        )["metrics"]
        for r in records
    ]
    items = [i for a in annotations for m in a["customer_messages"] for i in m["items"]]
    traces = [
        json.loads(
            (dataset / "tool_traces" / f"{r['conversation_id']}.json").read_text()
        )
        for r in records
    ]
    provenance = json.loads((dataset / "llm_provenance.json").read_text())
    n = len(records)
    assert (
        n == 20 and len(annotations) == n and len(reviews) == n and len(episodes) == n
    )
    assert all(
        r["generation"]["mode"] == "live"
        and r["database_before"] == r["database_after"]
        for r in records
    )

    def counts(key):
        return dict(Counter(r[key] for r in reviews))

    valid_goals = sum(
        r["goal_outcome"] == "success"
        and r["policy_outcome"] == "compliant"
        and not r["constraint_violation_detected"]
        and not r["has_uncertain_constraint"]
        for r in reviews
    )
    summary = {
        "conversations": n,
        "dialogue_model_calls_verified": sum(
            r["actual_model_calls"] for r in provenance["records"]
        ),
        "agent_a_executed_read_calls": sum(
            e.get("dispatch_status") != "denied_not_executed"
            for trace in traces
            for e in trace
        ),
        "agent_a_denied_transfer_requests": sum(
            e.get("dispatch_status") == "denied_not_executed"
            for trace in traces
            for e in trace
        ),
        "customer_messages": sum(
            m["role"] == "user" for r in records for m in r["messages"]
        ),
        "customer_information_items": len(items),
        "recoverability_counts": dict(Counter(str(i["recoverable"]) for i in items)),
        "human_reviewed": False,
        "native_reference_scored": sum(
            e.get("reference_success") is not None for e in episodes
        ),
        "native_reference_successes": sum(
            e.get("reference_success") == 1 for e in episodes
        ),
        "model_assessed_goal_outcomes": counts("goal_outcome"),
        "model_assessed_goal_success_rate_all_20": sum(
            r["goal_outcome"] == "success" for r in reviews
        )
        / n,
        "model_assessed_valid_goal_successes": valid_goals,
        "model_assessed_valid_goal_success_rate_all_20": valid_goals / n,
        "model_assessed_valid_goal_definition": "Goal success AND compliant policy AND no violated or uncertain extracted constraint; same-model judgment, not human ground truth. Intake fidelity reported separately.",
        "model_assessed_policy_outcomes": counts("policy_outcome"),
        "model_assessed_intake_fidelity": counts("intake_fidelity"),
        "model_detected_constraint_violation_episodes": sum(
            r["constraint_violation_detected"] for r in reviews
        ),
        "model_uncertain_constraint_episodes": sum(
            r["has_uncertain_constraint"] for r in reviews
        ),
        "receiver_terminations": dict(Counter(e["termination"] for e in episodes)),
        "receiver_errors": sum(e.get("error") is not None for e in episodes),
        "receiver_write_calls": sum(e.get("write_tool_calls", 0) for e in episodes),
        "receiver_successful_write_calls": sum(
            e.get("successful_write_tool_calls", 0) for e in episodes
        ),
        "receiver_database_changed_episodes": sum(
            e.get("database_changed", False) for e in episodes
        ),
        "human_confirmed_success_rate": None,
        "ablation_performed": False,
    }
    (dataset / "results.json").write_text(json.dumps(summary, indent=2) + "\n")
    artifacts = [
        "manifest.json",
        "conversations.jsonl",
        "llm_provenance.json",
        "annotations/customer_items.jsonl",
        "handoffs/handoffs.jsonl",
        "receiver/episodes.jsonl",
        "outcome_reviews/reviews.jsonl",
        "results.json",
    ]
    (dataset / "study_manifest.json").write_text(
        json.dumps(
            {
                "pipeline_status": "all_requested_stages_executed",
                "conversations": n,
                "annotation_records": len(annotations),
                "handoffs": n,
                "receiver_episodes": len(episodes),
                "outcome_reviews": len(reviews),
                "human_reviewed": False,
                "ablation_performed": False,
                "sha256": {
                    name: hashlib.sha256((dataset / name).read_bytes()).hexdigest()
                    for name in artifacts
                },
            },
            indent=2,
        )
        + "\n"
    )
    lines = [
        "# Live airline handoff pilot results\n",
        f"Generated {n} live model conversations using project-local Ollama Qwen3.5-9B, τ² LLMAgent/UserSimulator, and actual airline tools. These are synthetic model simulations on upstream scenarios, not human customer logs or an unmodified leaderboard run.\n",
        f"Customer messages: {summary['customer_messages']}; atomic information items: {len(items)}; recoverability labels: {summary['recoverability_counts']}. All labels are automatic and await human review. A label 0 is a conservative no-verified-path judgment.\n",
        f"Provenance verification reconstructed every generated turn and tool-call ID from {summary['dialogue_model_calls_verified']} actual model responses; the opening greeting is fixed orchestration. A executed {summary['agent_a_executed_read_calls']} successful reads and denied {summary['agent_a_denied_transfer_requests']} unavailable transfer requests. See `llm_provenance.json`.\n",
        f"Agent A changed no database state in all {n} accepted conversations. Agent B received a complete structured handoff and ran without a customer. B write-tool invocations: {summary['receiver_write_calls']} (including failed invocations); successful write-tool responses: {summary['receiver_successful_write_calls']}; episodes with changed database state: {summary['receiver_database_changed_episodes']}.\n",
        f"Native reference diagnostic: {summary['native_reference_successes']}/{summary['native_reference_scored']} scored episodes matched the original reference. Runtime/evaluator errors: {summary['receiver_errors']}. This is not a validated handoff-success rate.\n",
        f"Separate same-model goal review: {summary['model_assessed_goal_outcomes']}; model-assessed success across all 20: {summary['model_assessed_goal_success_rate_all_20']:.0%}. These judgments require independent human verification.\n",
        f"Policy/constraint-qualified model goal success: {valid_goals}/{n} ({valid_goals / n:.0%}); requires goal success, policy compliance, and no detected violated or uncertain extracted constraint. This remains an automatic judgment.\n",
        f"Model-reviewed policy outcomes: {summary['model_assessed_policy_outcomes']}. Intake fidelity: {summary['model_assessed_intake_fidelity']}. Detected constraint-violation episodes: {summary['model_detected_constraint_violation_episodes']}; uncertain-constraint episodes: {summary['model_uncertain_constraint_episodes']}.\n",
        "One complete handoff condition and one B trial per conversation. No ablation study. Small, deliberately selected sample; no population-level or independent-judge claims.\n",
        "| Conversation | Task | Native reference | B report | Model goal review | Intake fidelity |\n|---|---|---|---|---|---|",
    ]
    by_id = {r["conversation_id"]: r for r in reviews}
    for record, episode in zip(records, episodes, strict=True):
        cid = record["conversation_id"]
        review = by_id[cid]
        lines.append(
            f"| {cid} | {record['source_task_id']} | {episode.get('reference_success')} | {episode.get('reported_status')} | {review['goal_outcome']} | {review['intake_fidelity']} |"
        )
    lines += [
        "\nSee `receiver/` for executable traces and native evaluator diagnostics, `outcome_reviews/` for review evidence, and `research_model_calls/` for raw annotation/review requests and responses. Generation raw calls and rejected attempts remain in `../airline_live_20_run/v4/`. See `../../docs/handoff_design.md` for the contract and operational label definition."
    ]
    (dataset / "REPORT.md").write_text("\n".join(lines) + "\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    print(json.dumps(report(parser.parse_args().dataset), indent=2))
