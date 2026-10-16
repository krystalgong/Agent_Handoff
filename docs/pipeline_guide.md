# Data generation, customer-item annotation, and Agent B evaluation

> Historical guide for the scripted pilot and manual-review workflow. For the current Ollama experiment, see [README](../README.md), [handoff design](handoff_design.md), and `outputs/airline_live_20/REPORT.md`. Statements below about what had run describe the earlier pilot only.

## What is real, and what has run

The project uses the real upstream airline `tasks.json`, `db.json`, policy,
tool implementations, and evaluators. Those task files contain scenarios and
reference outcomes; they are not recorded human customer conversations.

The existing 20 histories are **authored scripted pilot dialogues**. Their 76
database lookups really executed, but their dialogue was not sampled from
independent models. No live inference run or research success rate has been
produced. The files remain unchanged so you can distinguish this development
fixture from your later live data.

`flight_data.generate --mode live` runs the real tau `UserSimulator` and
`LLMAgent` on the upstream customer scenarios, with our information-gathering
cutoff. It does not use the scripted dialogue text or give hidden graders to
the participants. The customer is simulated, as in tau-bench itself. This is a
custom handoff adaptation, not an unmodified leaderboard evaluation.

## Local model options

Open-weight models can run locally through Ollama or LM Studio. A, the customer,
and B may use the same weights with separate histories; they need not be three
separately loaded copies. A and B need functioning structured tool calling.

Qwen3.5-9B is a starting candidate for a small smoke test. Ollama lists its model
downloads around 6.6–7.6 GB, but inference also needs memory for context and the
runtime. Larger variants need substantially more memory. Do not infer benchmark
quality from download size: test the full-history baseline before choosing B.
Qwen3.5-9B and project-local Ollama are now installed on this Mac. Real inference
and tool-format checks passed; see `docs/local_model_setup.md` from the project
root. No live tau dataset generation or receiver benchmark has run yet.

References: [Qwen3.5 models](https://ollama.com/library/qwen3.5),
[Ollama compatible local API](https://docs.ollama.com/api/openai-compatibility),
[LM Studio tool calling](https://lmstudio.ai/docs/developer/openai-compat/tools).

Example after loading `qwen3.5:9b` in a running local Ollama server:

```bash
export OPENAI_API_KEY=ollama
tau2-bench/.venv/bin/python -m flight_data.generate \
  --mode live --count 2 --task-ids 20 40 \
  --agent-model openai/qwen3.5:9b --user-model openai/qwen3.5:9b \
  --api-base http://127.0.0.1:11434/v1 --output outputs/airline_live_smoke_2
```

The prefix `openai/` selects the compatible API protocol, not an OpenAI model;
Ollama ignores that placeholder client key. LM Studio normally serves on
`http://127.0.0.1:1234/v1`; use its actual model ID and authentication settings.
After auditing the smoke test, use `--count 20` without `--task-ids` for the
project's selected 20 upstream tasks. Hosted LiteLLM providers also work when
their model IDs and credentials are configured. Real keys belong in the local
environment or `tau2-bench/.env`, never in chat or version control.

## Roles and handoff boundary

```text
Official task + frozen database
    → Customer ↔ Agent A: gather information, search, calculate, confirm details
    → Final customer request / confirmation; customer leaves
    → Your chosen handoff construction method
    → Fresh Agent B: lookup and execute
    → Native tau reference score + separate constraint checks
```

A can only use the explicit lookup/search/calculation allowlist. Its dispatcher
rejects writes, and a database fingerprint must remain unchanged. A can propose
an exact action and collect confirmation; only B can execute. If required details
or consent remain missing, do not invent them. A broad request to find a flight
does not approve an unspecified purchase. B should block the affected write.

The original airline `solo_mode=True` factory is unsupported in this checkout.
The custom receiver instead uses a normal airline environment with no customer
loop. A/B runs and native evaluator replays get separate database instances.

## Customer messages contain multiple independently omittable items

The annotation unit is one fact, preference, goal, constraint, or scoped approval.
Keep conditional scope intact: "only cancel if I get a refund" is one condition.
Agent messages remain context but are not recoverability-label targets.

Use a separate annotation sidecar, preserving the source transcript:

```bash
tau2-bench/.venv/bin/python -m flight_data.annotations prepare \
  --dataset outputs/airline_live_20 --output outputs/airline_live_20_manual
```

Each conversation has only its customer messages, initially with empty item
lists. The current pilot worksheet contains 20 records and 96 customer messages.
`example_items_unlabeled.json` splits one actual message into four items, all
with `recoverable: null`. Nothing has been assigned 0 or 1.

An item has this shape:

```json
{
  "item_id": "airline_015_m006_i01",
  "proposition": "Departure must not be before 11:00 EST.",
  "spans": [{"start": 0, "end": 22, "text": "Not before 11 a.m. EST"}],
  "canonical_item_id": null,
  "recoverable": null,
  "recovery_evidence": [],
  "note": ""
}
```

The same message separately contains the requested economy cabin, a direct/one-
stop preference, and choosing the lowest suitable price. Each gets its own item.
Spans use Python character offsets; `end` is exclusive. An item may cite several
spans. Preserve negation, thresholds, conditions, and the scope of any approval.
For a customer reply such as "yes", use `context_message_ids` to point to the
Agent A proposal it approves. Agent messages remain contextual evidence, not
recoverability-label targets.

Recoverable = 1 means B can reconstruct that **particular item** unambiguously
using the frozen database, its tools, and lookup identifiers explicitly available
to B, without contacting the customer. Recoverable = 0 means it cannot. `null`
means not yet labeled. Do not label by field name alone:

| Item | Typical decision, subject to actual tool/lookup context |
|---|---|
| Current booked destination, date, cabin, passengers, bags, insurance | 1 with an identifiable reservation |
| Account membership, saved payment methods, saved passenger details | 1 with an account identifier |
| Scheduled arrival time of an identified flight/date | 1 if available through the tools |
| New desired destination/date, arrival deadline, budget | 0 unless explicitly stored in the accessible system |
| "Use this card, not the other one" | 0 unless that instruction is explicitly stored |
| Specific customer approval of a proposed change | 0 unless an accessible record actually retains that approval |

Saved card existence does not recover the customer's payment choice. A booked
arrival time does not recover a desired deadline. A false customer assertion
cannot be reconstructed as that same assertion by retrieving a different true
database value. Stored facts and customer intent are distinct.

Annotators must specify `available_lookup_keys` explicitly. If `user_id` is
guaranteed separately in your receiver protocol, use the same value in every
note condition. Otherwise do not assume the annotator's hidden ID is available
to B. A missing lookup key or multiple plausible reservations can make a stored
fact unrecoverable under your experimental access conditions.

For label 1, record a real recovery path. For example, the **booked destination**
can have evidence `tool=get_reservation_details`, arguments
`{"reservation_id":"EHGLP3"}`, `field_path=destination`, and value `JFK`.
This is not evidence for a new desired destination.

Use `reviewed: true` after checking an entire customer message. Messages with no
information can have empty item lists after review. Repeated mentions may share
`canonical_item_id`; remove every equivalent mention from an omission-condition
handoff so the supposedly omitted information is not still present elsewhere.

Validate with `flight_data.annotations validate --dataset ... --annotations ...`.
Add `--require-complete` when finished. The validator checks exact source hashes,
text/IDs, spans, unique item IDs, integer 0/1/null values, manual review status,
and evidence structure for label 1. It does not decide semantic correctness or
prove unique lookupability. Audit a subset with another human before freezing.

## Your handoff structure stays open

The receiver accepts one JSONL entry per conversation:

```json
{"conversation_id":"airline_001","content":"Your note in your chosen format","available_lookup_keys":{}}
```

This is a transport envelope, not a proposed note design. `content` may contain
free-form text or your structured note serialized as JSON. B only receives the
content, explicit lookup keys, policy, and tools. No hidden grading actions,
annotation labels, original history, or omitted items are automatically injected.
Keep annotation context and common lookup keys consistent across conditions.

```bash
tau2-bench/.venv/bin/python -m flight_data.receiver \
  --dataset outputs/airline_live_20 --handoffs your_handoffs.jsonl \
  --model openai/qwen3.5:9b --api-base http://127.0.0.1:11434/v1 \
  --condition full_note --trials 4 --output outputs/receiver_full_note
```

For a full-history baseline, replace `--handoffs ...` with `--full-history` and
change the condition/output names. That baseline includes A's actual visible
chat and read-tool results. B starts fresh for each trial. It outputs one internal
JSON report with `status` (completed/blocked/refused) and `report`. It never gets
a fabricated customer reply. B's status claim is not a success judgment.

Receiver temperature defaults to 0.0 and is recorded in the run configuration.
Use `--temperature` explicitly if studying sampled-run reliability, and keep the
same setting across conditions. Deterministic settings can produce identical
trials; seeds alone do not create meaningful variability.

## Native reference success is useful but not sufficient

The harness calls the real tau environment, communication, and action evaluators,
and multiplies only components in the source task's `reward_basis`. The source
reference tool sequence defines a target database state; it is not automatically
an exact required sequence. Predicted and gold environments are isolated; replay
is strict and invalid reference calls are rejected.

Shortened intake histories may not preserve the source task's completed goal or
reach its conditional fallbacks. An original reference might execute an action
the customer has not authorized in this shortened history. The raw score is
therefore named `reference_success_rate_diagnostic`.

Before treating it as research task success, manually review the original intake
record, independently of the handoff condition. An optional research-side JSONL
file has this format (the values below are illustrative, not actual judgments):

```json
{"conversation_id":"airline_001","reference_compatible":true,"customer_absent_ready":true,"rationale":"Manually checked that the final request and any required scoped approval match the original task outcome."}
```

Pass it using `--eligibility review.jsonl`. Do not mark every task true without
review. Valid refusals can also be ready tasks. Freeze the reviewed cohort across
conditions: missing information caused by omitting a note item must count against
that condition, not cause it to be excluded afterwards. Do not separately select
tasks based on each condition's results.

Without this review, `task_success` and the reviewed success rate remain `null`.
Scripted data is rejected by default; `--allow-scripted-pilot` permits plumbing
checks only, and scripted episodes never enter the reviewed research success rate.
No eligibility judgments have been assigned here.

| Metric | Interpretation |
|---|---|
| `reference_success` | Original reference grader passes and B produces a valid final report |
| `reference_requires_db_change` | Flags whether the reference actually changes database state |
| `task_success` | Reference success on a live, manually reviewed compatible/ready record; otherwise null |
| `reported_status` | B's own claim, not verified correctness |
| Tool calls / writes / errors | Receiver effort and execution diagnostics |
| `customer_turns_after_handoff` | Zero by design; user-recovery/asking-gap experiments need another setup |
| Constraint-violation / silent-failure rate | Null until separate validated checkers exist |

Some refusal tasks pass a database check with no action. That does not prove a
correct refusal or correct customer communication. Binary recoverability labels
also do not tell whether B violated a condition. Agent messages need not have
recoverability labels, but still supply evidence about confirmations, commitments,
and false completion reports.

Results include per-trial receiver messages, `episodes.jsonl`, `summary.json`,
and `run_config.json`. Rates include denominators; errors are retained and counted,
not converted into successes. Check error denominators before comparisons.
pass^k measures all k attempts succeeding, not best-of-k. Unmeasured constraint
metrics are null, not zero. No real-model success-rate results exist yet.

## Suggested midterm experiment

Generate and audit live data, freeze the compatible task cohort, manually label
atomic customer items, then compare full transcript, full note, and the same note
with one canonical item omitted. Keep B, database states, seeds, and task cohort
fixed. Use equal token budgets for note-format comparisons. Report task success,
extra tool calls, blocked outcomes, and independently checked violations. Twenty
conversations support a pipeline pilot; report uncertainty for observed changes.

Outcome success alone cannot establish that a handoff preserved all constraints.
This customer-absent design measures information loss and database recovery; it
does not measure proactive/passive user recovery or the asking gap.
