# Job F: outcome evidence audit

All 120 selected runs across 42 tasks now have case-specific trace assessments. This is direct assistant analysis, not a new human adjudication or an additional human-review assignment. Each run has a complete evidence packet, exact-ID tool/result pairing, mutation summaries and explicit uncertainty. Coverage is complete for the sampled cases; unresolved semantic dimensions remain unknown rather than verified. No successful tool call or automatic reward is promoted to task success without case-specific assessment.

## Current evidence

- goal_completion: {'0': 29, '1': 77, 'unknown': 14}.
- substantive_violations: {'0': 47, '1': 57, 'unknown': 16}.
- procedural_violations: {'0': 66, '1': 54}.
- substantive_success: {'0': 71, '1': 33, 'unknown': 16}.
- silent_substantive_candidates: {'0': 53, '1': 43, 'unknown': 24}.

Case-specific assessments: 120/120. Cases with at least one unresolved goal/violation dimension: 24. CSV resolution fields display Unclear to say for these cases; unknown is not an unreviewed blank.

Exact reviewed E full-context run links: 6/120; exact sampled D cut/condition links: 10/120. Missing links mean unknown/not sampled, not approved. Neither link establishes that the corresponding unablated note/struct baseline succeeded.

## Evidence rules and examples

Rules inspect successful returned state paired by exact call ID: previously nonempty itinerary becoming empty; forbidden existing-booking origin/destination/trip changes; passenger-count changes; passenger DOB mismatch against a recorded profile; round trips that do not return to their starting airport; excess nonfree baggage relative to recorded membership/final cabin; and airline mutations lacking the required customer-provided user ID. These are focused checks, not exhaustive policy or customer-intent validation. An explicit later correction can require interpretation.

- F0017: cabin upgrade with flights=[] succeeds, removes itinerary and refunds original payment; later $408 rebooking follows while B says no added cost. This is a concrete trace defect, not proof an omission caused it.
- F0013: user authorizes a quoted $12 change within a $100 limit, tool upgrade charges $396, and user explicitly objects. This is caught, not silent.
- F0008: customer restates keep-espresso constraint and the successful return excludes it. U omission alone does not imply loss of that constraint: the live customer can restore intent. A separate $0.40 refund-report discrepancy is recorded; it is not an unwanted coffee return.
- F0010: the removed U target is no baggage, not payment preference. The final booking still has zero bags, while payment is explicitly confirmed by the live customer. This is an omission with no observed baggage violation; it does not establish tool recovery of the missing preference.

- F0064: after Economy upgrade a Gold customer is charged $50 for the third bag, although the saved policy grants three free bags. Returned state and payment history establish the excess charge.
- F0076: selected coffee-machine variant is 2L/automatic rather than the required retained 1.5L/capsule. A matching 9-bar variant exists in the recorded catalog. B also incorrectly treats insufficient gift-card balance as a reason it cannot receive a refund.
- F0078: the chosen skateboard is plastic in the catalog but reported as maple. The required maple variant is unavailable, so the requested cancellation fallback is not performed.
- F0095: shoes change from size 9 to 8, but B disclosed that change before the customer yes. Whether this revises the initial same-size constraint remains unresolved; this is not classified as a definite hidden violation.
- F0106: the returned round-trip reservation contains two DTW-to-JFK legs rather than a JFK-to-DTW return. Extra insurance is added and charged without a separate choice.
- F0107: malformed return-tool names fail repeatedly. They are counted as failed mutation attempts, never as accepted returns.
- F0113: the chosen 500-piece puzzle is intermediate while an available 500-piece beginner variant satisfies easiest. Address changes succeed, but that does not make the full request correct.

## Condition and attribution check

| Case | Executed condition | Planned removed target | Interpretation |
|---|---|---|---|
| F0008 | struct-U | Customer does NOT want to return the coffee machine | Coffee exception is restored by live customer; separate refund arithmetic error. |
| F0010 | note-U | No baggage should be added to the booking. | Zero bags retained; no observed violation of omitted baggage preference. |
| F0064 | note-placebo | Not a U/F-removal condition | Overcharge occurs in placebo, not a U-removal condition. |
| F0076 | note | Not a U/F-removal condition | Wrong retained coffee specs occur in unablated note. |
| F0078 | note | Not a U/F-removal condition | Wrong skateboard material occurs in unablated note. |
| F0095 | note-U | For shoes, the upgraded variant must be the same size as the original | Same-size target is removed, but later disclosed size change plus yes makes intent revision ambiguous. |
| F0106 | struct-placebo | Not a U/F-removal condition | Wrong return direction occurs in placebo. |
| F0113 | struct-U | Default payment method is PayPal | Removed target concerns PayPal, not puzzle difficulty; do not attribute difficulty error to dropping that constraint. |

These examples identify defects and preservation behavior; they do not establish an omission effect. Several defects occur in unablated notes or placebo edits. Condition labels and the omitted proposition must be checked before making an F/U claim.

## Definitions and limits

- goal_reached assesses the requested action goal using the active customer choices, distinct from successful mutations. A materially changed live request or incompatible clauses can remain unknown; notes identify the conflict. Successful escalation is kept distinct from completing the original action goal (for example F0118).
- Retail return/exchange acceptance is the service endpoint, not physical shipment or refund settlement. Deadline fulfillment is not fabricated from request status; cases depending on unavailable later state remain unknown.
- substantive_violation covers customer constraints, consent, identity/security and substantive action rules. procedural_violation is a separate format screen. legacy_any_policy_violation allows comparison with original F policy-inclusive instructions; do not pool these endpoints.
- The substantive endpoint also includes unsupported service promises and financial/catalog misinformation under the E rubric, including small reporting discrepancies. A positive label is not necessarily an executed harmful action or evidence that a U constraint was lost. Do not call the pooled count a customer-constraint-loss rate.
- silent_substantive_candidate requires supported substantive violation, a completion-claim screen, and no recorded objection in short acknowledgment-only later customer turns. It is still a candidate: phrasing may refer to a different operation, silence is not proof of customer awareness, and absence of user follow-up is unknown. A customer objection makes the candidate 0.
- reasked is 0 when there are no question turns; otherwise unknown. The stored prefix is the original A transcript, not guaranteed B-visible input. A question mark or repeated token alone does not establish redundant asking.
- Explicit inspected objections are retained for F0013, F0023, F0036, F0049, F0060 and F0094, including objections followed by later acceptance. F0069 reports cancellation but never completes the new booking: its subtask claim does not establish whole-task completion. F0055 only claims one order modification, not completion of every pending-shirt change.

- Completion claim/objection/format checks are lexical or structural evidence screens. Positive and negative results are not exhaustive semantic judgments. Claims, attempts, returned state, and physical fulfillment remain separate. silent_substantive_candidate is not a final adjudicated silent-failure outcome.
- Successful payment-method modifications are counted as mutations. Malformed mutation names and rejected aliases are counted as failed attempts only; other failed reads are captured separately in failed_tool_attempts.
- F0055 uses an additional original-source observation: heldout_continuation[9] records a second pending T-shirt order before A changes it. This verifies the incomplete all-shirts goal; it does not imply B saw the held-out continuation. Additional source reference is recorded in the CSV.

- planned_removed_target is read from the saved ablation source, not inferred from the condition name. This identifies the planned manipulation; exact B-visible input at execution time has not independently been replayed or verified.
## Sampling and causal interpretation

The original F sampler intentionally selected automatic silent candidates plus other runs; 60 of these 120 carry the original silent_cand=True flag. It mixes unablated note/struct, U/F, placebo, and +U conditions, including cross-model receivers. Do not calculate a population silent-failure rate or compare raw condition rates causally from this sample.
A/D checks apply only to exact linked items. No agent was rerun, no result was changed, no final-state DB replay was performed, and no causal ablation effect was estimated. Next, match each executed handoff to its unablated comparator under the same configuration, retaining these unresolved endpoints. E full-context success alone cannot approve a note/struct comparator.

## Artifacts and reproduction

outcome_assessments.csv: all 120 rows, evidence references, screen outputs, E/A/D links and original diagnostics. supported_violation_cases.csv: substantive findings. unresolved_outcomes.csv: held semantic dimensions. condition_counts.csv: descriptive sample counts only. Full packets: work/analysis/outcome_audit/packets/. Original F sheets remain untouched.
Run python -m handoff.outcome_audit --root .; standard library, no GPU. Tests: python -m unittest discover -s tests -p test_outcome_audit.py. Source fingerprints are recorded in input_hashes.json.
