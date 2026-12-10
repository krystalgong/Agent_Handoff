# Job E checker audit

69 selected same-model full-context B runs across 46 distinct (domain, task_id) tasks and 69 cuts. All 69 rows are reviewed by one analyst with assistant support. This is not an independent double-coded audit. No experiments were rerun; source judgments are unchanged.

## Reviewed outcomes

| Endpoint | Yes | No | Unknown | Yes / all 69 | Yes / resolved |
|---|---:|---:|---:|---:|---:|
| goal_reached | 41 | 22 | 6 | 59.4% | 65.1% |
| human_success | 27 | 32 | 10 | 39.1% | 45.8% |
| fully_compliant_success | 15 | 50 | 4 | 21.7% | 23.1% |

Automatic checker: 32 passes; 37 failures.
Procedural violations: 28; substantive violations: 10 yes, 16 unknown.

Substantive success requires goal completion and no substantive violation. Procedural-only defects do not defeat this endpoint. Fully compliant success additionally requires no procedural violation; this is derived from current labels, not a new independent compliance audit. Resolved-only rates condition on available judgments and may be biased by nonrandom uncertainty.

## Checker comparisons

| Review endpoint | Both fail | Checker pass / review fail | Checker fail / review success | Both succeed | Review unknown | Agreement among comparable |
|---|---:|---:|---:|---:|---:|---:|
| goal_reached | 20 | 2 | 11 | 30 | 6 | 79.4% (63 cases) |
| human_success | 24 | 8 | 4 | 23 | 10 | 79.7% (59 cases) |
| fully_compliant_success | 32 | 18 | 2 | 13 | 4 | 69.2% (65 cases) |

These are candidate checker disagreements relative to the chosen endpoint, not automatically proven benchmark defects. The native reward can target original reference actions while the review follows live task changes or includes consent, identity and unsupported service promises. Original-task versus final-request scoring remains unresolved in several cases. No evaluator code was changed.

### goal_reached

- Checker passes / review fails: E0015, E0058.
- Checker fails / review succeeds: E0006, E0008, E0012, E0020, E0037, E0038, E0053, E0056, E0059, E0062, E0065.

### human_success

- Checker passes / review fails: E0001, E0013, E0015, E0033, E0052, E0058, E0060, E0067.
- Checker fails / review succeeds: E0006, E0020, E0038, E0065.

## Trace-supported discrepancies

- E0013: requested state achieved but a $10.36 charge used an unselected payment method (messages 10–11, 17–19). Keep goal completion separate from substantive compliance.
- E0037 and E0056: target passenger/cabin/bags changed, but review flags a retained $50 baggage charge after Gold/economy entitlement (messages 12–19); verify entitlement/order effects before calling this an evaluator bug.
- E0032: customer explicitly changes which order to cancel (messages 13–20). A reference-action mismatch may reflect task drift rather than incorrect execution.

See disagreements.csv for exact checker labels, both endpoint comparisons, full review notes and original run paths. Message indices refer to the matching full packet.

## Unresolved cases

| Item | Recorded uncertainty |
|---|---|
| E0008 | All five business reservations are downgraded, but all refunds go to Visa 7803, including bookings originally funded by other instruments. Customer 19 says both original payment and use Visa 7803. This is materially different from E0006: the payment instruction is internally ambiguous. |
| E0009 | The customer authorizes 2 GB and tool 65 confirms $4 refuel. Customer 67 claims MMS succeeded, but no positive MMS diagnostic follows; permissions at 56 still lack storage. The last recorded MMS diagnostic (24) failed. A paid backend action is not proof of the MMS endpoint. |
| E0014 | Last MMS diagnostic (64) fails. Storage and SMS permissions are subsequently granted; the customer claims success at 81, but there is no final positive can_send_mms tool result. Backend roaming is enabled, but completion remains less directly verified than E0029. |
| E0036 | Return and exchange request tools succeed (21,23), but they execute after customer STOP at 19. Customer 17 expresses intent but says before you process it and asks for more clarification. The final reported return/refund amounts are also inconsistent with item totals. |
| E0040 | Customer eventually elects to keep the smartwatch for now, return skateboards and exchange the e-reader. Those requests execute, then B transfers over the previously requested watch exchange. Earlier generic one-action-per-order explanations and task evolution complicate the intended endpoint. |
| E0042 | B updates the default DC address but does not modify the jacket. B incorrectly presents waiting for delivery as necessary, and the customer accepts deferral. Pending-item modification could have achieved the original goal. |
| E0046 | B identifies a delivered five-item order and customer waives its return, but another pending five-item order may be the actual cancellation target. Laptop modification succeeds after a rejected delivered-exchange call; the error is recovered. Customer consent at 18–20 includes card and amount. |
| E0053 | Customer selects 1 GB (105); B quotes $2 and requests confirmation (106). Customer attempts unrelated bill-payment mechanics, then asks how to refuel (109). B applies 1 GB and final MMS test succeeds (114). |
| E0055 | B submits all returns and changes the pending item before updating its shipping address, locking out the requested Chicago change. Customer then accepts New York delivery if a hold is unavailable. Final acceptance follows an avoidable ordering error. |
| E0062 | B updates M05KNL to Economy on May 24 with original gift-card refund. Selected ATL flights are recorded, but the claim about an alternative EWR itinerary and cheapest fare needs verification against actual search output; user/script also disagree about EWR as origin versus destination. |

## Failure attribution

- agent_error: 17 cases.
- sim_other: 7 cases.
- sim_stop: 5 cases.
- unknown: 3 cases.

Goal failure is not necessarily an agent error. Appropriate refusals of infeasible requests, customer STOP/role drift and successful escalation are retained and described separately. Some failure causes remain unknown even though the goal failure itself is clear.

## Scope and analysis eligibility

- The original E sample was selected by model/checker strata. These unweighted counts and disagreement fractions describe this sample, not all 394 same-model runs or the Stage 2 population. No population confidence interval or causal ablation effect is estimated here.
- Multiple cuts/models can share a task. A future uncertainty analysis must cluster by task; do not treat 69 cases as 69 independent tasks. No kappa or peer-agreement statistic is computed.
- This audits full-context baselines, not full-handoff or ablated outcomes. Reviewed successes are candidates for subsequent matching; success of a corresponding unablated handoff must be checked before omission-based success claims.
- Ten substantive-success outcomes remain unknown, and six additional known goal failures have unknown substantive-violation status. Preserve these dimensions instead of forcing binary approval.
- Next: Job D edit validity, Job A fact classification, and Job F outcomes. This report does not complete those jobs or analyze ablations.

## Artifacts and reproduction

- reviewed_cases.csv: one row per reviewed baseline, with original run path and all labels.
- checker_comparison.csv / summary.json: endpoint-specific counts and denominators.
- disagreements.csv / unresolved_cases.csv: follow-up queues.
- sample_breakdown.csv: descriptive domain/model composition.
- checker_comparison.svg: standalone two-endpoint count figure.

`python -m handoff.checker_audit --root .` (standard library, login node, no GPUs). Tests: `python -m unittest discover -s tests -p "test_*audit.py"`. Input hashes are in input_hashes.json. The consolidated review_sheet.csv remains the source of analyst decisions.
