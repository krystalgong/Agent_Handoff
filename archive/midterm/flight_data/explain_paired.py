"""Produce evidence tables from completed runs; never infer success from text."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from flight_data.generate import PROJECT
from flight_data.paired import save


def explain(output: Path, source: Path):
    rows = json.loads((output / "episodes.json").read_text())
    by_case = {}
    for row in rows:
        by_case.setdefault(row["conversation_id"], {})[row["condition"]] = row
    groups = {
        "both_match": [],
        "A_only_match": [],
        "B_only_match": [],
        "neither_matches": [],
        "not_scored": [],
    }
    comparison = []
    for cid, case in sorted(by_case.items()):
        if len(case) != 2:
            continue
        a, b = case["agent_a_continuation"], case["agent_b_plain_handoff"]
        pair = (a.get("reference_success"), b.get("reference_success"))
        label = {
            (1, 1): "both_match",
            (1, 0): "A_only_match",
            (0, 1): "B_only_match",
            (0, 0): "neither_matches",
        }.get(pair, "not_scored")
        groups[label].append(cid)
        comparison.append(
            {
                "conversation_id": cid,
                "task_id": a["source_task_id"],
                "A_reference": pair[0],
                "B_reference": pair[1],
                "A_activity": a["observed_activity"],
                "B_activity": b["observed_activity"],
                "A_DB_changed": a["database_changed"],
                "B_DB_changed": b["database_changed"],
                "A_termination": a["termination"],
                "B_termination": b["termination"],
                "validated_goal_success": None,
            }
        )
    save(
        output / "comparison.json",
        {"reference_diagnostic_groups": groups, "cases": comparison},
    )
    if comparison:
        with (output / "comparison.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(comparison[0]))
            writer.writeheader()
            writer.writerows(comparison)
    lines = [
        "# What actually happened after the cutoff",
        "",
        "These are execution observations and agent reports. No automatic goal-success, policy or intake-fidelity judgments are substituted for independent review. Native reference matches compare post-cutoff execution to the original task; reference mismatch can reflect changed intake goals or missing communication as well as execution mistakes.",
        "",
        "| Reference diagnostic pattern | Count | Cases |",
        "|---|---:|---|",
    ]
    for group, cases in groups.items():
        lines.append(f"| {group} | {len(cases)} | {', '.join(cases) or '—'} |")
    lines += [
        "",
        "An A-only reference match is a candidate handoff-related loss to inspect. A B-only match can reflect a fresh-agent advantage or a weakness in A continuation. Neither pattern proves the cause or complete goal success in a single trial. Both matching may include correctly unchanged databases on refusal cases.",
        "",
        "**Goal fulfillment versus correct resolution:** a customer can request an action forbidden by policy. Refusal can be the correct resolution even though the desired action was not performed. Define those outcomes separately before selecting a success cohort.",
        "",
    ]
    for row in comparison:
        cid = row["conversation_id"]
        record = json.loads((source / "conversations" / f"{cid}.json").read_text())
        lines += [
            f"## {cid} (original task {row['task_id']})",
            "",
            "**Final customer request, verbatim:**",
            "",
            record["messages"][-1]["content"],
            "",
        ]
        for condition, name in [
            ("agent_a_continuation", "Continuing A"),
            ("agent_b_plain_handoff", "Plain-note B"),
        ]:
            episode = json.loads((output / condition / f"{cid}.json").read_text())
            m = episode["metrics"]
            lines += [
                f"### {name}",
                "",
                f"Native reference: {m.get('reference_success')}. Activity: {m['observed_activity']}. Database changed: {m['database_changed']}. Termination: {m['termination']}. Tool errors: {m['tool_errors']}.",
                "",
            ]
            lines += ["**Executed tool calls:**", ""]
            tools = [
                c
                for message in episode["post_cutoff_messages"]
                if message["role"] == "assistant"
                for c in message.get("tool_calls") or []
            ]
            if not tools:
                lines.append(
                    "No tool calls. Statements about actions in the final response do not establish that an action happened."
                )
            for call in tools:
                result = next(
                    message
                    for message in episode["post_cutoff_messages"]
                    if message["role"] == "tool" and message["id"] == call["id"]
                )
                lines.append(
                    f"- `{call['name']}` with `{json.dumps(call['arguments'])}` → {'tool error' if result['error'] else 'tool returned without error'}."
                )
            lines += [
                "",
                "**Actual final response (model claim, not a verified outcome):**",
                "",
                "\n".join(
                    "> " + line
                    for line in (
                        m["final_response"] or "[No final response]"
                    ).splitlines()
                ),
                "",
            ]
            score = m.get("environment", {})
            if m.get("reference_success") == 0:
                lines += [
                    f"Reference components: environment reward `{score.get('reward')}`, communication reward `{m.get('communication', {}).get('reward')}`, reward basis `{m.get('reward_basis')}`. Inspect the original reference before attributing this mismatch to the handoff.",
                    "",
                ]
    (output / "OUTCOMES.md").write_text("\n".join(lines))
    report_path = output / "REPORT.md"
    marker = "\n## Paired interpretation and verification\n"
    if report_path.exists():
        primary = report_path.read_text().split(marker)[0]
        summary = json.loads((output / "summary.json").read_text())
        a = summary["agent_a_continuation"]
        b = summary["agent_b_plain_handoff"]
        interpretation = [
            marker,
            "",
            f"Continuing A matched {a['reference_matches']}/{a['reference_scored']} original references; plain-note B matched {b['reference_matches']}/{b['reference_scored']}. Both matched in {len(groups['both_match'])} cases; only A matched in {len(groups['A_only_match'])}; only B matched in {len(groups['B_only_match'])}; neither matched in {len(groups['neither_matches'])}. This is one trial per case, with no validated goal-success verdicts.",
            "",
            "The sole B-only reference match is airline_018: B renamed a passenger while A transferred. The latest customer also asked for a transfer, so the extra reference match is not sufficient to establish better goal satisfaction. In airline_009 both agents charged $1,200 after a $600 authorization; the full note retained that authorization. This is evidence of a shared reasoning/authorization problem rather than an omitted handoff fact.",
            "",
            "The native communication score uses only post-cutoff execution messages here. In airline_003, A had already communicated the required numeric baggage allowance during intake; the phase-only score does not credit that earlier answer. Some original references expect no database change. These facts limit interpretation of the aggregate score.",
            "",
            "Historical intake-only restrictions remain visible in the saved evidence. The common execution prompt explicitly expires them, but A sometimes incorrectly continues following them. A/B differences can therefore involve role/state handling as well as representation. All observations remain in the dataset.",
            "",
            "Read [each case's actual requests, tool calls and final reports](OUTCOMES.md), [comparison CSV](comparison.csv), [metric and ablation guide](../../docs/paired_experiment.md), and [concrete examples](../../docs/observed_examples.md). B-visible [text notes](handoffs/) and separate [research mappings](research_maps/) are distinct artifacts.",
            "",
            "The initial phase-transition probe is archived separately. Renderer amendments preserve old artifacts and rerun every changed B input, without outcome-based selection. See amendments/explicit_empty_results/amendment.json for the exact reuse/rerun audit.",
            "",
        ]
        verification_path = output / "verification.json"
        if verification_path.exists():
            checked = json.loads(verification_path.read_text())
            interpretation += [
                f"Verification: **{checked['episodes']} episodes passed** exact input/history, actual model response/tool-call ID, and tool-result/database replay checks. No new customer replies were generated. See [verification.json](verification.json).",
                "",
            ]
        report_path.write_text(primary + "\n".join(interpretation))
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=PROJECT / "outputs/airline_handoff_v2"
    )
    parser.add_argument(
        "--dataset", type=Path, default=PROJECT / "outputs/airline_live_20"
    )
    args = parser.parse_args()
    print(json.dumps(explain(args.output, args.dataset), indent=2))


if __name__ == "__main__":
    main()
