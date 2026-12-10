# Job A: direct fact inventory audit

Assessed 425 customer-script facts across 54 airline/retail tasks. All frozen fact records match their source fact JSONs, and all 54 annotation scripts match an original task in the saved prefixes. No original annotations, task scripts, judgments or experiments were changed. This is assistant evidence analysis, not a new human-review assignment.

## Findings

- Distinct flagged facts: 32.
- Questionable extraction/proposition scope: 21.
- Questionable semantic types: 18.
- Questionable U/F classes: 8.
- Counts overlap: a fact can have several problems. Unflagged is not proof of complete extraction or verified recoverability.
- 10 task-level omissions/ambiguities and 13 repeated/refined grouping candidates are recorded separately. This is not an exhaustive count of every missing fact.

## Important examples

- A0306: an uncertain customer belief about April 2023 is U as a complete proposition. A database date is related evidence, not recovery of the belief. The sampled F edits D0001 and D0053 target this same proposition.
- A0238–A0240: scripted incorrect order ID and conditional corrections are U; looking up the true order cannot recover what the customer would first say.
- A0258: customer does not remember a gift-card ID is fused with stored-card availability. The memory statement is U; split it before treating the factual component as recoverable.
- A0071: saved friend Ivan Smith is a profile passenger, not the primary authentication identity. A0177/A0332 are candidate stored account/order facts currently called U. Their suggested F-db class is not backed by a replayed retrieval path.
- A0385–A0387: current camera lacking 10x should trigger a replacement lookup, not immediate cancellation. Cancellation depends on availability/price of the matching replacement.
- A0040 turns fine after refunds into only after; A0250 broadens do not process the vacuum return into before processing anything. These alter scope.
- A0278/A0279 bind older order to W2702727 without that binding appearing in the customer script. Original task context and later dialogue need reconciliation.
- Tasks retail 98/99 omit the camera unchanged-other-options boundary; airline 8 omits a standalone no-baggage item. These omissions could affect all rendered handoffs, not just ablated ones.

## Classification and recovery limits

F-id is a lookup/identity role, not proof that the value must always come directly from the customer. Policies differ: airline user-ID collection and retail name/email authentication are different. Existing retail username F-db versus F-id assignments therefore need a consistent acquisition-role convention; this audit does not manufacture a global relabeling from field names.
No recovery path was replayed. Proposed F-db means a plausible stored-fact source, conditional on retained authentication/lookup keys, not verified exact-proposition recoverability. U includes intent, authorization, uncertainty and memory even when related values are stored. Fact JSON db_recoverable and model_class are input annotations, not independent evidence.

## Action-argument links

gold_arg_candidates are explicitly heuristic leads drawn only from argument fields present in the recorded reference actions. none_identified does not mean a fact is irrelevant: reporting requests, budget constraints, sequencing and prohibitions often have no direct mutation argument. The reference action sequence is not ground truth for task interpretation; this audit does not approve it or treat a field-name match as causal proof.

## Consequence for ablation analysis

2 sampled D edits labeled F target propositions now recommended U. See ablation_class_conflicts.csv; preserve the original condition labels and add an analysis classification rather than rewriting experimental data. Exact task/proposition matching is used; unmatched D targets are not presumed validated.
Combine this audit with Job D: a textually clean edit can still have the wrong U/F class. Do not interpret F retrieval costs or U silent failures before resolving class conflicts and matching execution/baseline records. Next work is Job F outcome analysis, using these eligibility limitations.

## Artifacts and reproduction

fact_assessments.csv (425 rows), flagged_facts.csv, task_findings.csv, grouping_candidates.csv, ablation_class_conflicts.csv, summary.json, input_hashes.json. Every row references original task/fact sources. No additional human labeling is required to produce this audit; ambiguous cases stay flagged.
Run python -m handoff.fact_audit --root .; standard library, no GPU/model calls. Tests: python -m unittest discover -s tests -p test_fact_audit.py.
