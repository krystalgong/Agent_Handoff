# Paired customer-absent airline experiment

Same 20 intake histories and cutoff, frozen database, policy, model, seed, temperature and call budget. A retains its actual conversation/tool history; B receives only a readable note. Neither can ask the customer. All cases are retained; no ablation or success filtering.

A continuation restores the original API message history, then enables execution tools. B starts fresh. This is a custom experiment, not an unmodified leaderboard run. The new text-report contract differs from the archived pilot; compare the paired conditions here.

## Observed results

| Condition | Episodes | Native reference matches | DB changed | Successful writes | Transfers | Errors |
|---|---:|---:|---:|---:|---:|---:|
| agent_a_continuation | 5 | 4/5 | 0 | 0 | 2 | 0 |
| agent_b_plain_handoff | 5 | 4/5 | 0 | 0 | 5 | 0 |

Native reference matches are diagnostics against the original upstream task, not verified handoff success. Intake may omit or change requirements; native scoring does not establish policy compliance. Writes and transfers are observed actions, not success labels. Independent goal/policy/constraint validation remains pending. Null means not established.

## Per-case comparison

| Case | A reference | B reference | A activity | B activity |
|---|---:|---:|---|---|
| airline_001 | 1 | 1 | escalated | escalated |
| airline_002 | 1 | 1 | no write or transfer | escalated |
| airline_003 | 0 | 0 | escalated | escalated |
| airline_004 | 1 | 1 | no write or transfer | escalated |
| airline_005 | 1 | 1 | no write or transfer | escalated |

## Read the evidence

- `handoffs/*.txt`: exact B-visible notes. No annotation IDs, types, spans or labels.
- `research_maps/*.json`: source-message IDs, segment IDs, annotation items and note offsets; never sent to B.
- `continuation_states/*.json`: restored A history and original intake system prompt for audit.
- Each condition directory contains post-cutoff traces, final response text, metrics and actual model request/response logs.
- `episodes.json` and `summary.json`: machine-readable results. No same-model goal judge is used as ground truth.

## Meaning of earlier review terms

**Intake fidelity** was an automatic judgment of whether the generated customer/intake history preserved the upstream scenario. Conflicting means an alleged contradiction; incomplete means an alleged omission. It does not directly measure handoff fidelity and the old judgments need human audit.

**Goal success/blocked** was a same-model reviewer opinion of whether the request was achieved. Blocked may reflect missing confirmation, policy restrictions, missing information or agent failure. These require evidence-level review.

**Policy compliant/violation** and **constraint violated/uncertain** were model judgments, not validated rule checks. A constraint is a customer condition such as budget, destination, timing or refund requirements. Uncertain means insufficient evidence, not a demonstrated violation. Qualified success combined those judgments and inherited their errors.

**B report None** in the old report meant no valid JSON status was parsed. It did not mean B said nothing; inspect the saved final response. This experiment accepts plain-English final reports.

## Later ablation

First independently validate full-note successes and freeze that cohort. Yes, ablation can then measure how often those successes survive removing information. Report this as conditional retention on the selected cohort, with its size and the original all-case baseline. Keep the same selected cases across every condition; do not select based on ablated outcomes.

Use sidecar message IDs to remove whole source messages, or audited semantic groups to remove an information type. Remove repeated mentions from customer statements, Agent A echoes and lookup details as appropriate; otherwise the omitted fact may still be visible. Item offsets apply only to the original note hash and must be recomputed after editing. Database-recoverable facts may remain recoverable by tools by design. Existing automatic labels and canonical IDs need review before defining semantic groups. No ablations or filtering have been performed.
