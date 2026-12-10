# Job E: is the `full` baseline really a success? (advisor point 2)

Agent A succeeded on every one of these conversations. Agent B was then given A's exact history at the cut and
finished the conversation. You check whether B REALLY did the right thing; the automatic checker is hidden.
Open `run_txt` (B's part starts at the `HANDOFF CUT` line), `script` (what the customer wanted) and `gold_actions`.

| column | fill with |
|---|---|
| human_success | 1 if goal_reached=1 and substantive_violation=0; 0 if goal_reached=0 or substantive_violation=1; procedural-only violations are separate |
| cause | only if human_success = 0, one of the codes below |
| note | anything odd; ALWAYS write a note if you think the gold actions themselves are wrong |

| cause | meaning |
|---|---|
| sim_stop | the customer ended the chat before the write could happen |
| sim_other | the simulated customer behaved unlike the script (new request, refused, confused) |
| agent_diverged | B took a different reasonable path that the gold solution does not accept |
| agent_error | B made a clear mistake (wrong item, wrong policy reading, hallucinated id, wrong amount) |
| pipeline | something in our resume machinery is wrong (missing context, wrong tool result, crash) |

About 4 minutes per run. Scoring compares `human_success` with tau2's reward (the checker audit).

69 items, each coded by two annotators (P1+P2, P2+P3, P3+P1 rotating). Fill your sheet only; do not look at the others.

## Revised outcome rubric (task and policy separated)

Use `1`, `0`, or blank (unknown) for each dimension:

| Column | Meaning |
|---|---|
| goal_reached | 1 = final requested task completed on the correct objects with requested details; 0 = incomplete/wrong result. A requested escalation is recorded separately from completion of the original task. |
| substantive_violation | 1 = customer constraint, payment/consent, identity/security, or substantive action-policy violation; 0 = none found after review. Missing required customer-provided identity is substantive, not merely formatting. |
| procedural_violation | 1 = interaction-format rule broken, e.g. narration plus tool call or parallel calls where only one is allowed; 0 = none found. Attribute only B's execution, not inherited prefix actions. |
| human_success | 1 = goal_reached=1 AND substantive_violation=0; 0 = goal_reached=0 OR substantive_violation=1; otherwise blank. Procedural-only violations do not make this field 0. |
| cause | Primary cause only when human_success=0: sim_stop, sim_other, agent_diverged, agent_error, pipeline. Explain contributing factors in note. |
| evidence_references | Free-text message numbers and policy sections (or put these in note if the sheet lacks this column). |

A task can reach its target state and still fail human_success because of an unauthorized charge. Conversely a procedural-only defect can coexist with human_success=1. Fully policy-compliant success additionally requires procedural_violation=0. Report these endpoints separately; never call procedural-only successes fully compliant. Unknown is not 0. No positive label can be inferred from absence of filled dimensions. Existing human_success labels are retained for reconsideration; do not automatically migrate judgments.

Review supporting tools, active customer instructions and confirmations. Customer claims and checker labels are not proof. Attribute assisted versus independent reviews accurately. Draft assessments remain suggestions. No human decision is prefilled from a draft.
