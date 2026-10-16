> Archived v1 contract. For the current plain-note handoff, continuation baseline, separate research mappings and metric definitions, see [paired experiment](paired_experiment.md) and [text template](plain_handoff_template.txt). Existing v1 artifacts are preserved.

# Complete handoff, version 1.0

The executable contract is [complete_handoff.schema.json](../schemas/complete_handoff.schema.json), generated from `flight_data/handoff.py`. Each conversation receives a separate structured JSON handoff. `handoffs/handoffs.jsonl` wraps those documents as receiver inputs. This run uses one complete handoff condition; no ablation is performed.

| Field | Purpose |
|---|---|
| `lookup_context` | A unique account identifier actually supplied in the customer messages; no hidden task identifiers are added. |
| `final_customer_request` | The customer's exact last message, not an inferred approval. |
| `customer_information` | Atomic customer statements with exact source spans, source message IDs, context IDs, and information kinds. These are machine extractions and can be incomplete. |
| `constraints_and_preferences` | References to extracted conditions and preferences. |
| `authorization_items` | References to extracted approvals. The transcript determines their actual scope and validity. |
| `customer_goal_items` | References to all historical goal mentions; B resolves current scope against the final request and chronology. |
| `agent_a_work` | Zero database writes, actual read calls/results already available to A, and separately identified denied tool requests. |
| `execution_requirements` | Policy compliance, specific consent, mutable-data checks, and blocking rules. |
| `transcript_appendix` | The entire original visible conversation. It is authoritative over paraphrased information items. |

This deliberately complete handoff preserves every original message, even if extraction misses an item. It is a starting condition for a later compression/omission experiment, not an optimized short summary. Database-recovery labels, annotation rationales, research-only database queries, original task graders, and reference actions are excluded from B's input.

Agent B receives the handoff, airline policy, and the real airline tools in a fresh environment with the exact same frozen database. There is no customer simulator after handoff. B can execute permitted updates, refuse prohibited requests, or report `blocked` when details or confirmation are missing. A request to find or change a flight does not automatically authorize a specific priced purchase.

# Annotation definition

Only customer messages are targets. Each message can have multiple information items, each with its own `recoverable` integer. A message can mix recoverable stored information and nonrecoverable intent, so there is no single message-level label.

Label **1** requires a matching existing fact, an explicit retained account lookup route, and actual read-tool field evidence. The automatic catalog covers account fields, reservation fields, booked airport-to-city joins, flight status, and matching scheduled-flight search results when the tools expose them. Label **0** means the automatic procedure did not verify such a route for that particular proposition. Goals, future preferences, conditions, and approval normally receive 0 even when the desired value coincides with a database value. An incorrect customer claim is not recoverable as a true system fact.

These are machine-assisted pilot labels. Positive field values and source spans are checked mechanically, but item extraction, semantic correspondence, and negative labels still need human audit. `reviewed: false` records that no human has reviewed the message. The annotations preserve original text, exact offsets, database fingerprint, method, evidence, and review status in separate files.

# Evaluation

The receiver saves all actual tool calls and results. Native τ² environment, communication, and action evaluators compare each trajectory to its original task reference. That score is a **diagnostic**, since bounded intake and removal of the customer can change which original actions are appropriate. In particular, leaving the database unchanged can match a refusal task without proving that B understood the request.

A separate local-model review examines goal outcome, policy compliance, item-level constraints, and intake fidelity against the original scenario. It sees research-side scenario information only after B has finished. This reviewer uses the same Qwen weights as the simulated participants, so its judgments are correlated and are not independent ground truth. Report its success rate separately from native reference success. Human-confirmed task success remains unset until a human audits eligibility and outcomes. Preserve blocked, uncertain, protocol-error, and failed runs; do not silently count them as successful completion.

Extraction uses a database-aware fact pass and a separate intent/condition pass to reduce omission of non-database information. Both remain machine proposals. Duplicate semantic mentions are preserved with source spans; exact duplicate span/kind items are merged. Generic `canonical_item_id` values currently group only identically normalized propositions, not a validated semantic equivalence graph.

The intake dispatcher rejects unavailable transfer calls with an explicit tool error and continues collecting information. Such events have `dispatch_status: denied_not_executed`; the environment transfer tool is never invoked. Attempted database writes still invalidate the attempt. Successful read calls and dispatcher denials are distinguished in the trace and can be replayed/checked separately.

# Intake cutoff

For this pilot the controller collects exactly four customer replies. Its final-turn instruction asks for a consolidated request or confirmation with remaining conditions. It then ends intake without another A reply, irrespective of whether the model emits a control marker. Early control markers are stripped and do not end the loop. No dialogue text is filled in by templates beyond the fixed opening greeting. This bounds the experiment reproducibly, but does not guarantee the customer has supplied enough authorization to execute. The fidelity review flags scenario omissions or conflicts; B can legitimately be blocked.

Source anchoring can repair case or a trailing punctuation mark in a model quote only when its literal words match a customer source uniquely (or uniquely within the specified turn). The exported quote is copied from the actual source and its offsets must match exactly. Word paraphrases are rejected and retried. Original proposals remain in raw model-call logs.

If an extraction paraphrases a citation, a separate model call selects an exact supporting span from the customer messages without changing the proposed information item. The replacement must pass the same exact-source checks. Both the original proposal and repair request/response remain logged. Exact matching requests can reuse their retained model response on restart; this cache never substitutes authored conversation text.

The native communication evaluator checks substrings in B's assistant messages, including its internal report. It does not establish that the absent customer actually received a notification or that the statement is semantically correct. Treat it as an original-reference diagnostic.
