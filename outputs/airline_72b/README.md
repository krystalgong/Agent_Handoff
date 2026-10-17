# airline_72b: One-version-per-scenario handoff and information-cost experiment

## Status and models

**Cluster run pending.** The 15 supplied intake histories (9 F and 6 U-only) are retained, with their original 72B provenance. They are replaced by actual new 72B conversations when the cluster job runs. No previous 9B annotation, note, execution or success result is reused. `agent_A/results.csv` and `agent_B/results.csv` initially contain headers only; this means not run. See `research/status.json` for the current recorded phase and scope.

All new model stages use **Qwen/Qwen2.5-72B-Instruct-AWQ**, served by vLLM. This is an AWQ-quantized 72B model, not full-precision 72B. The default is seed 1 and temperature 0. The endpoint must advertise the requested model ID. The job records the actual checkpoint snapshot revision, GPU and serving environment. No local Ollama fallback exists in this entry point.

**Selection rule: one version per scenario, prefer F, otherwise keep U.** A scenario is identified by `(base_task_id, item_id)`, not the original task alone. For example, `35__always_insure_aarav` and `35__traveller_dev_ahmed` are distinct scenarios and both remain. From the 24 supplied histories, we retain 15 scenarios: nine have F available, and six have only U. JSON/TXT copies are formats of one history; only the JSON is kept here.

Both F and U use the airline database. F means the selected target is additionally represented in the initialized system state. U means that target remains conversation-only; other facts in its database can still be recoverable and ablated. This variant label is not assigned to all items in a conversation. Some F variants have hard enforcement; analyze those separately from soft F behavior. Stored passenger attributes do not by themselves establish the customer's choice of traveller, and database restrictions do not establish a customer preference or authorization.

## Files: one purpose per location

```text
config.json                         model, endpoint, seed, intake/execution budgets
source/
  database.json                     frozen base airline database
  tasks.json                        the 15 selected scenario variants and initial-state patches
  meta.json                         F target definitions, recovery pointers and narrow checks
  policy.md                         airline policy
agent_A/
  conversations/<case>.json          one canonical raw intake per case, with tool messages
  results.csv                       one row per regenerated intake; A is read-only
agent_B/
  annotations/<case>.json            customer items + observed system-fact items + optional progress
  handoff/<case>/full.txt            exact full note sent to B
  handoff/<case>/ablated/*.txt        exact single-item ablated inputs, after planning
  ablation_plan.csv                 eligible/excluded items and exclusion reasons
  results.csv                       ONE detailed table for all full/ablated B executions
research/
  status.json                       pending/completed scope, counts; never task success
  import_manifest.json              original selected history hashes
  selection.json                    retained scenario IDs and prefer-F/otherwise-U rule
  imported_recovery_audit.json       no-model replay of facts from selected supplied histories
  run_contract.json                 immutable code/config/source hashes for a run
  server.json                       endpoint model advertisement
  cluster_environment.json          actual job/checkpoint/GPU (created on cluster)
  manual_outcomes.csv               evidence-backed human success judgments (initially header only)
  maps/<case>.json                   note offsets and semantic group IDs; not sent to B
  traces/<case>/<condition>.json     exact B responses, tools, metrics, database hashes and diagnostics
  model_calls/<case>/<stage>/*.json  native raw LLM requests/responses
  annotation_cache/                 raw extraction/reconciliation calls and intermediate annotations
  verification.json                 no-inference replay check, created after execution
```

There are no per-case README files, per-case result Markdown copies, duplicated B conversation folders, or duplicate compact-result JSONs. Raw inference logs and tool traces have different purposes and remain available for audit. The four pipeline stages are also separate in the code. Old data have a recovery archive outside this project, not a competing active output directory.

## What A and B do

A and the customer are genuine tau LLMAgent/UserSimulator participants using the 72B endpoint. A sees only read tools and the dispatcher denies any non-read call. Its database must remain unchanged. A fixed six-customer-reply cutoff keeps the boundary explicit; it does not guarantee complete information or authorization. Incomplete/failed intake is recorded, not silently rewritten until successful. A's results describe simulated intake time and token use (both A and the customer simulator), reads, denied calls and cutoff status. **A has no booking-success score because it is not the executor.**

B receives the airline policy, tool definitions and one handoff note. It has no new customer replies, hidden task goal, answer key, research labels, item IDs, spans, recovery evidence or recovery hints from the annotations. Baseline and ablated runs each start from a fresh identical case-initialized database. They share model, seed and execution budget. The native reference diagnostic includes shared intake communication in every condition.

## Concise handoff

Each section heading appears once, followed by bullets. System facts are grouped under one entity label rather than repeating the customer/reservation/flight label for every field: lookup identifiers, customer identity/claims, current requests, preferences, constraints, authorization and scope, observed system facts, optional progress, unresolved details, and the exact final customer message. Superseded customer items are excluded. Repeated identical lines and customer facts represented by the same verified system field are consolidated. IDs already shown in protected lookup keys are not repeated as separate system-field lines. No earlier full transcript or raw JSON tool-result dump is sent to B.

The renderer is deterministic from the annotation. Semantic extraction, current-status reconciliation and completeness still require human review. A full note is an experimental full-information condition, not a certified perfect summary.

## Annotations and recovery

Customer and system items are different:

- `customer_items`: exact customer quote/span, source message ID, information kind, status, scoped context, proposition, stable item/group IDs, protection status and verified recovery evidence when available.
- `system_items`: individual scalar fields from successful observed read results. Each has a stable item/group ID, entity/field/value, source call/result message IDs, recovery type and actual evidence. No extra facts fetched only for research are silently inserted into B's handoff.
- `progress_items`: optional reported summaries, not evidence that a write happened.

`recoverable=1` means a factual value is returned by the stated read and was checked against **this case's initialized database**. `recovery_evidence` gives the tool, arguments, result field path and expected value; all positive paths are replayed. A zero means no verified path, not proof of impossibility. Database matches do not establish that someone selected a passenger, chose a flight, expressed a preference, or authorized a purchase. Those intentions remain protected even when a related value is stored.

The base database is loaded from `source/database.json`, then patched by the selected task's `initial_state` in `source/tasks.json`, separately for every run. For example, Kevin's saved birth date is added by the F patch. Looking only at the base JSON can miss that value.

### Search context versus stored information

For `search_direct_flight(origin="ORD", destination="PHL", date="2024-05-26")`, the query arguments are **what the agent searched for**. They are not automatically recoverable facts. Returned flight origins, destinations, prices, times and availability are system-fact items with exact result paths. A reservation's stored travel date is recoverable through its reservation record. A date entered into a search, or the customer's desired destination, may be a customer requirement and must remain in the request. Flight labels carry query context to distinguish date-specific prices; this context is not itself asserted as a returned date field.

Recovery is conditional on available lookup keys/context. The evidence describes a verified read path with concrete arguments; it is not proof of a globally minimal retrieval strategy. Retained user/reservation IDs and customer requests supply the primary context. Review dependency chains before interpreting a removal as recoverable. No annotation-derived recovery instruction is supplied to B.

## Ablations

The job finishes all full baselines first, then runs **one semantic information group per ablated condition**, on all cases rather than a success-selected cohort. One group can link repeated occurrences of the same grounded field. There is no multi-item ablation yet.

Protected: requests, preferences, constraints, authorizations/scope, uncertain statements, observed user/reservation lookup identifiers, and the unchanged final customer message. Optional progress is a separate ablation family. Identifier facts are protected for this first study even though some are technically stored in the database.

Recoverable candidates are excluded if protected, invisible in the full note, or still literally visible elsewhere after removal (including the final message or progress). Broad ambiguous values need semantic review. This is deliberately conservative: it can exclude valid candidates, and it cannot prove that every paraphrased equivalent has been found. Review the plan and annotations before making final research claims. Machine-only pilot runs remain `annotation_reviewed=False`.

Other non-core customer items can be planned too, but `recoverable=0` items require human review of their nonrecoverability and scope before execution. Core customer requirements are never removed automatically. Marking an annotation reviewed should follow actual inspection, not merely toggling a flag. Any change to an already executed note/annotation requires a fresh run dataset rather than overwriting baseline outputs.

Each ablated input is saved once under `handoff/<case>/ablated/`; its result is one CSV row and one detailed trace. No ablation has run locally yet. The job records genuine runs, errors and interruptions without replacing failures with scripted conversations.

## Agent B results.csv dictionary

| Column(s) | Meaning |
|---|---|
| `conversation_id`, `task_id`, `variant`, `condition`, `seed`, `model` | Case and execution identity; variant is F/U, `full` is baseline, and `without_*` is one removed group. |
| `status`, `error` | Runtime termination and error type. A final response is not task success. |
| `omitted_group_ids`, `recoverability_type`, `information_type` | Removed group, retrieval-source category, and field type (for example birth_date, route, flight_time, price, availability); blank for full baseline. |
| `f_enforcement`, `annotation_reviewed` | Hard/soft variant distinction and annotation review status. |
| `handoff_characters`, `handoff_bytes` | Exact note length. |
| `handoff_tokens`, `handoff_tokens_saved` | Exact server-tokenizer count for note text only and savings versus full. Blank if tokenizer endpoint unavailable. Excludes chat template/policy/tools. |
| `prompt_tokens`, `completion_tokens`, `token_usage_complete` | Total API-reported tokens over B calls. Prompt tokens include repeatedly sent context, policy and tools. Partial usage is flagged. |
| `execution_seconds`, `model_seconds`, `tool_seconds` | B wall-clock time, model-call time and tool-dispatch time. Excludes model startup, scheduling, intake, annotation, note tokenization and evaluation. |
| `model_calls`, `read_tool_calls`, `write_tool_calls`, `successful_write_tool_calls`, `tool_errors` | Actual attempts and tool responses. A successful write response is not proof of the right action. |
| `database_changed` | Final database differs from the common cutoff state. |
| `goal_before`, `goal_after` | Supplied narrow goal predicate before/after execution; goals may already hold at cutoff. |
| `planted_constraint_violated`, `goal_and_no_planted_violation` | One supplied target constraint and a limited combined proxy. Not all constraints/policy. |
| `native_reference_match`, `evaluator_error` | Native variant reference diagnostic or scoring error. Not validated overall success. |
| `validated_task_success`, `human_reviewed` | Blank until an evidence-backed manual outcome is provided; 1/0 is reviewed success/failure. |
| `target_recovery_observed` | A read returned the removed target value. Does not prove the model used it correctly. Blank for full/non-factual progress. |
| `delta_execution_seconds`, `delta_prompt_tokens`, `delta_completion_tokens`, `delta_read_tool_calls` | Same-case difference versus full; positive means extra cost. |
| `baseline_goal_proxy`, `goal_proxy_lost`, `native_reference_lost` | Paired diagnostic changes, not validated-success loss. |
| `final_report` | B's actual final text, properly CSV-quoted, including newlines. Its own claims are not evaluator conclusions. |
| `trace_file`, `handoff_file`, `started_utc` | Links to exact saved evidence and start time. |

Timing is measured with a monotonic clock. Token usage is API-reported, not estimated by character count. Local tool calls may take milliseconds; inference often dominates. Dollars are not inferred from tokens for a self-hosted cluster. GPU-hour cost requires your allocation/accounting rate. Cache effects, task ordering and load affect latency: a single trial is a pilot observation; repeat with prespecified seeds/order for stronger cost claims.

## Final success and analysis

There is no certified full success rate yet. Inspect required outcome, every active customer constraint, authorization scope and applicable policy against the actual tools and final state. Enter reviewed judgments into `research/manual_outcomes.csv` with case, condition, `validated_task_success` (0/1), reviewer and evidence; leave uncertain judgments blank. Regenerate the one result CSV without inference:

```bash
python -m flight_data.cluster_study --refresh-csv
```

For initial plots, compare `condition=="full"` to the matching omitted-item row, using token savings, extra read calls, latency change and clearly named outcome proxies. Separate recovery types and hard/soft F cases. Later, a prespecified cohort with **validated** full-note success can measure success retention; keep the cohort constant across removals and report the denominator. Do not select on ablated outcomes or label narrow goal checks as final success.

## Run and verify

See [the cluster instructions](../../hpc/README.md). The workflow is resumable and hashes code/config/source/inputs; changing the contract cannot silently reuse old execution results. Failed runs remain recorded. Verification makes no model calls and checks input notes, exact quotes, recovery values and tool/database replay; it does not certify semantic completeness.

## Local preparation checks

The selected 15 prefixes are replay-checked against their matching initialized databases without model inference; see `research/imported_recovery_audit.json` for case/item counts and `research/local_validation.json` for tests. These preparation checks are not new 72B execution or ablation results.
