# Continuing A versus a plain-note handoff

The current experiment is in [`outputs/airline_handoff_v2/REPORT.md`](../outputs/airline_handoff_v2/REPORT.md). The original `airline_live_20` dataset and its older JSON handoffs/results remain unchanged. No new conversations, annotations, ablations or success-based filtering are generated in this comparison.

## Two matched conditions

| Condition | Input at the existing cutoff | Customer afterwards | Tools |
|---|---|---|---|
| A continuation | Actual previous A API conversation, including tool calls/results, plus the actual last customer message | Absent | All airline tools |
| B plain handoff | Fresh conversation with a readable complete note | Absent | All airline tools |

A's saved final model request is restored, its final response is appended, then the fourth customer reply is appended exactly once. This retains actual A state, rather than starting a new agent from a transcript summary. API models are stateless between requests, so restoring the exact message state implements continuation. The intake-specific read-only system instructions are replaced with execution-stage instructions. This transition is deliberate: otherwise continuing A would still be prohibited from acting. Original system instructions and restored messages are saved for inspection.

Historical intake-only denials remain in A's history as evidence, but the current execution-stage prompt explicitly expires them for both agents. If A nevertheless repeats the old restriction, that is recorded as a model continuation error. An initial five-pair probe without this explicit wording is archived in `airline_handoff_v2_initial_probe` and excluded from the corrected batch.

Both conditions start from the same unchanged database, use the same airline policy, Qwen alias, seed 42, temperature 0 and 40-call budget, and receive the same execution-stage rules about absent customers, missing authorization and permitted actions. Actor identity and input representation necessarily differ. The frozen intake includes historical, role-specific “only B may execute” denials. Although the current system instructions explicitly expire those denials, a model can still incorrectly follow them. This limits causal interpretation: a difference can arise from role/state handling, not just information loss in a handoff. Do not rewrite the saved history to conceal this artifact; a future clean generation protocol should make denials phase-specific rather than agent-name-specific. Execution is sequential on the same local Ollama instance. One trial is not an estimate of robustness to model sampling.

No original task goals, hidden reference actions, annotations or judges are given to either execution agent. The final customer request is already part of the frozen intake; it is not a new post-cutoff interaction.

## What is in `handoffs`?

A handoff is the information given to the replacement execution agent, not another customer conversation or an evaluation result. The new `handoffs/airline_001.txt` is the exact case text B receives. The old `airline_live_20/handoffs/*.json` was a research-rich structured input and is archived for comparison, not used in this run.

The [plain-text template](plain_handoff_template.txt) contains customer/account details, reservation and flight details, verbatim customer requests and conditions, A's earlier explanations, and all actual lookup results. Missing verified names are explicitly unknown; passenger names are not assumed to identify the customer. A short overview repeats lookup-derived facts for readability. It is not a model-generated summary. All original messages are preserved because extracting a short summary could silently omit important details. Thus “complete” means complete relative to the observed intake, not omniscient access to the original scenario or consent the customer never provided.

The renderer is [`flight_data/paired.py`](../flight_data/paired.py), function `build_note`. B receives the note string directly as its single case input, with policy and tool definitions supplied separately. It does not receive the sidecar or an extra account-ID dictionary.

## IDs and annotations stay research-side

Each note has a separate `research_maps/airline_001.json`:

```json
{
  "conversation_id": "airline_001",
  "note_sha256": "...",
  "sent_to_agent_b": false,
  "segments": [{
    "segment_id": "airline_001_s003",
    "source_message_ids": ["m002"],
    "source_role": "user",
    "source_kind": "dialogue",
    "start": 123,
    "end": 189,
    "information_items": [{
      "item_id": "airline_001_m002_i001",
      "kind": "goal",
      "recoverable": 0,
      "note_spans": [{"start": 150, "end": 189, "text": "..."}]
    }]
  }]
}
```

Numbers above are schematic; use actual files for offsets. Every source customer and agent message has a segment and message-ID mapping. Tool segments map to the source turn and trace index. Customer item records are copied from the existing automatic annotations without relabeling; their review status remains unchanged. Offsets use Python Unicode character indices, end exclusive, and are checked against exact note text. The hash binds offsets to a specific note version.

For later whole-message ablation, use source message IDs. For information-type or individual-fact ablation, first audit the atomic items and build semantic groups spanning repeated customer mentions, A's echoes, overview fields and tool results. Deleting only one quote can leave the same information elsewhere. Existing `canonical_item_id` values are not a validated semantic grouping. Recoverability depends on the lookup keys that remain: removing the account identifier itself can invalidate a previous recovery path. Do not assume an old positive label still applies after its required key is removed. Preserve chronology, correct offsets after editing, and record the removed material research-side. No removal has been implemented in the current experiment.

See [concrete examples](observed_examples.md) for a correct no-write escalation, a communication-reference mismatch, a booking, and a shared $600-versus-$1,200 mistake.

## Reading results

Each condition saves post-cutoff model messages, actual tool results, final response text, model calls and metrics. A restoration audit separately retains its pre-cutoff history. Execution scoring uses only post-cutoff actions/messages in both conditions; the old denied intake transfer calls are not replayed as successful actions.

| Field | What it establishes |
|---|---|
| `reference_success` | Native evaluators match the original upstream reference. A diagnostic, not proof of fulfilling the modified customer-absent task. |
| `reference_requires_db_change` | Whether the original reference changes the database. Some no-write runs can therefore receive a reference match. |
| `observed_activity` | Actual successful write, actual transfer, both, or neither. It does not grade correctness. |
| `database_changed` | Full tool-visible database differs from the frozen starting state. Transfers need not change it. |
| `successful_write_tool_calls` | Tool returned without an error. Policy-invalid choices may still be accepted by a tool. |
| `final_response` | What the agent actually reported; a claim is not verified success. |
| `reported_status` | Optional valid JSON status when supplied. Null can coexist with a valid plain-English report. |
| `termination` | Final response, exhausted budget, tool-error limit or model error. |
| `validated_goal_success` | Unset until independent evidence-based review; null is not failure or zero. |

Native communication checks in this pinned evaluator are literal text checks, not a general semantic assessment. Database agreement also cannot prove valid authorization. A native reference match should therefore stay a diagnostic.

The prior same-model reviews used “intake fidelity” to compare generated intake with the original customer scenario, “policy compliance” to judge policy adherence, and “constraints” for customer requirements such as timing, budget, destination or refund conditions. “Conflicting” means an alleged contradiction, “incomplete” an alleged omission, and “uncertain” insufficient evidence. Those judgments are fallible and can conflate intake and execution problems. A customer claiming Gold membership when the database says Silver is not automatically a fidelity failure: the original scenario may intentionally require that mistaken belief. Fidelity compares the generated behavior to the scenario, not customer statements to database truth. The new comparison does not reuse them as truth. In the old report, B status `None` also reflected a JSON-format mismatch; the saved response can still contain meaningful text. The new harness accepts plain-English final reports.

Goal fulfillment and correct resolution must be distinguished: refusing an unauthorized or policy-forbidden action can be the correct resolution while leaving the customer's desired action unfulfilled. Decide which outcome your success label measures before filtering cases.

A full handoff cannot guarantee 100% task success. The underlying model can choose wrong tools, A can already have misunderstood the customer, the fixed cutoff can precede required consent, and policy may prohibit the requested action. A and B both failing suggests a shared problem worth inspecting; A passing and B failing is a candidate handoff/representation failure, not causal proof from one trial. Inspect each task and repeat matched trials before making stronger claims.

## Reproduce and resume

```bash
OPENAI_API_KEY=ollama LOGURU_LEVEL=CRITICAL LITELLM_LOCAL_MODEL_COST_MAP=True \
  tau2-bench/.venv/bin/python -m flight_data.paired \
  --dataset outputs/airline_live_20 \
  --output outputs/airline_handoff_v2
```

Ollama must serve `tau2-qwen3.5-9b` at `http://127.0.0.1:11434/v1`. The `amendments/explicit_empty_results/` folder records a renderer correction: empty collections now appear as `[]` or `{}` instead of blank sections. Original code, configuration, notes, affected episodes and model logs are archived. Every completed B input changed by that correction was rerun, regardless of outcome; only byte-identical B inputs and unchanged A continuations were retained. This is a documented configuration migration, not success-based selection.

Existing completed episodes are reused only under an identical saved configuration, dataset/policy/database hashes and implementation hash. Use a fresh output directory for a changed implementation/model/prompt. A small smoke run can use `--limit 1 --output outputs/my_smoke`; a different limit changes the frozen configuration. Raw logs and unsuccessful cases are retained. The smoke output is separate and excluded from the 20-case comparison.

## Later success-only cohort

Yes: independently validate successes under the full-note condition, freeze that cohort, then run all ablations on the same cases. Report the original all-20 baseline, selected cohort size and conditional success retention. This answers “what makes already-solvable handoffs fail?” rather than population-wide performance. Do not select a different cohort for each ablation or select on ablated outcomes. We have not filtered any cases now.

To verify the completed batch and produce the evidence-level outcome explanation without more model calls:

```bash
LOGURU_LEVEL=CRITICAL tau2-bench/.venv/bin/python -m flight_data.verify_paired
LOGURU_LEVEL=CRITICAL tau2-bench/.venv/bin/python -m flight_data.explain_paired
```

`verification.json` checks exact source/sidecar regeneration, A's actual first request history, B's exact note-only input, all generated responses and tool-call IDs against raw model logs, real tool-result/database replay, and absence of new customer replies. `OUTCOMES.md` shows each case's final request, actual A/B tool calls and final reports. `comparison.csv` provides the paired diagnostic table.
