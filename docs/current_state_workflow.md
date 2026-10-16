# Current-state notes from supplied airline histories

## Inputs and continuation

The canonical 24 raw exports are under `outputs/airline_72b/agent_B/conversations`. The original import is preserved byte-for-byte under `_research/source/original_conversations`. Their recorded generator is Qwen2.5-72B-AWQ on the supplied task fork, not the local model. They are copied byte-for-byte into both agent folders. Generation metadata, original labels and `label_key` are retained in raw exports but excluded from execution input.

Each imported prefix ends at its original customer cutoff. A resumes the recorded assistant/user/tool message history with execution tools enabled. The exports omit original tool-call IDs; stable local IDs pair the unchanged names, arguments and results. They also omit tool-error flags: `Error:` results are reconstructed as errors and checked by actual replay. API-history cache hashes exclude locally generated timestamps, because timestamps are not sent to the model. A timestamp-dependent cache-metadata issue was corrected after verifying each retained A history against its actual first model request; original result records and the correction audit are retained. Quality counters in the original export are preserved as reported; they are not silently treated as validated error counts.

Both conditions use installed Qwen3.5-9B, seed 42, temperature 0, the same call budget, policy, case-specific initial database and no customer after cutoff. This is continuation of **72B-generated message state by a local 9B model**, not a same-model 72B control. Do not claim otherwise. A/B execution can still be compared on the same observed cases.

All 24 supplied gold paths were also checked locally: gold tool actions execute without errors, the supplied goal predicate passes, and the planted violation predicate is false. See `_research/gold_reference_validation.json`. This validates those narrow reference checks, not every natural-language policy condition.

The matching supplied F/U tasks, not unmodified original task IDs, determine initial state and reference checks. F twins can patch saved passengers, balances and other data. Every prefix read is replayed against its correct initialized environment and must match before execution. Input dictionaries are deep-copied for isolation. No blanket base-database reset is used.

## Annotation structure

Only customer messages are annotation targets. Each item includes:

| Field | Meaning |
|---|---|
| `item_id` | Stable ID from conversation ID, source-message ID and a hash of exact quote position/text/kind. Freeze before ablation; quote/kind edits change its identity. |
| `message_id` | Stable imported source ID, e.g. `m0002` for source index 1. |
| `source_span` | Exact original customer substring, with Python character offsets, end exclusive. |
| `kind` | Identity, stored fact, claim, goal, preference, constraint, authorization or other. |
| `proposition` | Human-readable interpretation, not a replacement for source evidence. |
| `current_status` | Active, explicitly superseded, or uncertain, proposed by the model. |
| `context_message_ids` | Context needed to interpret scope, especially confirmation. |
| `recoverable` | 1 for a matching asserted existing fact with a verified literal DB path; 0 when no such path was verified. |
| `recovery_evidence` | Actual read tool, arguments, field path and recovered value. |
| `human_reviewed` | False until a human reviews it. |

`customer_messages` also links each message to its item IDs and goal-item IDs. `user_behavior`, `relevance` and `conflict` are explicit null placeholders, not invented labels. Their operational definitions can be established before annotation later.

Extraction is per customer message to limit dropped/repeated/truncated output. Exact quote anchoring is checked. A separate required-key semantic audit classifies every extracted item, rewrites concise state prose and reconciles older goals with the latest request. Every original extracted item gets a decision; the audit cannot silently omit it. This verifies structural coverage, not semantic completeness. The model can still extract or summarize incorrectly. Raw requests/responses, rejected attempts and source quotes remain available for review. No hidden task goal is used to write the note.

### Two recoverability constructs must remain distinct

The supplied dataset has known planted F/U target labels: F places the planted information in the database too; U keeps it conversation-only. Those original target labels and checks are preserved in `annotations/source_labels/<conversation>.json`. They are not overwritten and are not assigned wholesale to every atomic item in a message.

The generic item `recoverable` field uses the previous conservative **asserted existing-fact retrieval** definition. A goal, permission or negative rule is not automatically a stored fact just because a related value appears in the DB. Its label can differ from the supplied planted-target recoverability construct. Positive values/paths are replay-checked, but semantic correspondence still needs review. A zero means no verified path, not proof of impossibility. Do not substitute these generic automatic labels for the known F/U treatment in a planted-item experiment. Review and link the planted target to its atomic occurrence(s) before that ablation.

Recoverability is conditional on retained lookup keys. Removing the account ID can invalidate an old recovery path. Hard-enforced F cases must remain separate from soft F behavior analyses.

## B-visible note and research map

The [template](current_state_template.txt) is current state, not conversation chronology:

- Customer identity and current requests.
- Active constraints, preferences and scoped authorization.
- Customer claims distinguished from observed system facts.
- Latest observed customer/account, reservation and flight records, consolidated by lookup.
- Current progress, attributed estimates/proposals and unresolved details.
- The exact final customer message once.

Superseded historical requests remain in annotations for research and are excluded from active note lines. Uncertain statements are explicitly marked. Only observed tool results enter the note; extra database queries made to label recoverability remain research-side. The note does not include earlier complete customer messages, agent dialogue, label keys, item IDs, types, spans or hidden graders.

`research_map.json` binds note character segments to source-message IDs and item IDs. B receives only `full.txt`, airline policy and tool definitions. `full_result.md` links a readable result page; `full_result.json` is a researcher convenience pointing to `../../results/<conversation>.json`; it is not part of B's input.

A full-state note is model-assisted and has not been independently certified complete or correct. It can lose or misinterpret something despite containing all mechanically mapped active extracted items. Retain this limitation when interpreting failures.

## Results and verification

A and B each save final response text, actual tools/results, state hashes, runtime termination, model logs and narrow goal/violation predicates. Native scoring replays **shared intake + execution** in both conditions, so earlier communicated information is credited consistently. Research-side task graders and predicates are never supplied to either agent.

The supplied `goal_check` can ignore the constrained attribute or already hold in the starting reservation. Report `goal_predicate_before_execution`; do not call an unchanged pre-existing goal an executed completion. The planted check can look at attempted writes even if a tool rejected them. `goal_and_no_planted_violation` is a limited proxy, not full authorization/policy/goal success. Correct refusal and unfulfilled demand can coexist. Complete-goal validation stays null.

`verify_state_workflow` checks imported file hashes, F/U initialization and intake reads, source spans/item IDs, positive recovery values, exact note regeneration and maps, A's actual first request state, B's exact note-only input, actual generated responses/tool-call IDs, no new customer replies, and replayed tool results/final database. It performs no new inference. Semantic truth/completeness still require independent review.

Exact quotation alignment uses actual customer substrings only. A name cited against a later account-ID turn can be relocated only to its uniquely supporting actual customer turn. Context links then point to that source turn’s preceding assistant message. Raw proposals, source alignment and metadata-only corrections are recorded under research logs and `_research/amendments`; these changes never silently alter B-visible text or select outcomes.

The original monolithic extraction attempt reached its output cap before any accepted result; its code/config and raw response are preserved in `_research/amendments/initial_extractor` and research model logs. The replacement extracts each customer message separately. Setup smoke results are under `outputs/_debug` and excluded from the 24-case report. No outcome-based selection occurs.

## Future data and ablation

For a new compatible raw-history batch, keep the same export contract (`task_id`, `history`, seed/provenance and label key), provide matching task/database files, and use a fresh output directory. Do not overwrite frozen histories or append new customers to the existing cutoff. Current code uses the installed local model; no new raw histories are fabricated as a fallback for imports.

Only full handoffs exist now. Later ablated notes can be placed beside `full.txt` within that conversation folder, with separate result paths and condition identifiers. Do not overwrite the full baseline. Audit the item and current-state extraction first, then define semantic removal groups spanning repeated propositions, system-record values, progress summaries and any final-message mention. One item ID can have several occurrences. The current map is a starting point, not an automatic semantic equivalence graph. Recompute offsets and hashes after editing; original source offsets always refer to raw messages.

Success-only ablation cohorts are possible after independent full-note outcome validation. Freeze the same cohort across all conditions, keep the original all-case baseline and report conditional retention and cohort size. Do not select on ablated outcomes. No filtering or ablation has been performed in this run.

Readable results can be regenerated without inference using `PYTHONPATH=tau2-bench/src tau2-bench/.venv/bin/python -m flight_data.summarize_state_results`. See `RESULTS.md` and each agent's `results/*.md`.
