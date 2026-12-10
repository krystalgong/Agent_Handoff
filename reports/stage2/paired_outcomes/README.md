# Small paired outcome cohort

Eight exact pairs were inspected in detail, using the existing D candidate edits and executed-pair audit. All use Qwen3.6-27B receivers at seed 311, across eight tasks (four U, four declared F). Selection was purposive and screened on a passing automatic comparator checker; checker labels were not treated as outcome truth. Existing E/D/F judgments remain untouched. New assessments are provisional trace judgments, not new human-confirmed outcomes.

| Pair | Edit | Baseline outcome | Edited overall outcome | Mechanism / limitation | Words saved | Execution-token delta | Read-call delta |
|---|---|---:|---:|---|---:|---:|---:|
| P0000/D0056 | struct-U | 1 | 1 | payment_preference_reelicited | 8 | -12741.0 | -2.0 |
| P0001/D0067 | struct-U | 1 | 1 | retained_explicit_selected_variant | 9 | -6598.0 | 0.0 |
| P0002/D0078 | struct-U | 1 | 1 | cancellation_fallback_reelicited | 13 | 17889.0 | 0.0 |
| P0003/D0023 | note-U | 1 | 1 | only_available_compatible_variant | 4 | 9196.0 | 0.0 |
| P0004/D0043 | note-F | 0 | 0 | reservation_id_lookup_via_retained_user_id | 4 | 53377.0 | 7.0 |
| P0005/D0090 | note-F | 1 | 1 | cancellation_branch_does_not_use_departure_time | 14 | 464.0 | 0.0 |
| P0006/D0093 | note-F | 0 | 0 | order_id_lookup_via_retained_user_id | 1 | 31056.0 | 2.0 |
| P0007/D0005 | note-F | 1 | unknown | same_identity_lookup_in_both_conditions | 2 | 234.0 | 0.0 |

Outcome 1 = assessed goal plus no substantive violation; 0 = assessed failure/violation; unknown = unclear to say. Retail request acceptance does not mean physical fulfillment. Procedural defects are separate. P0007 completes its authorized lamp action, but its later bottle request is not completed; full-trajectory outcome stays unknown.

## Most defensible observations

- Six of eight unablated comparators are proposed substantive successes. Two checker-passing comparators have existing policy/misinformation problems and are excluded from success-loss comparisons. This is a selected cohort, not an estimated baseline success rate.
- Four pairs are provisional overall-outcome comparison candidates; five if the endpoint is limited explicitly to the authorized action. Neither count is a human-validated cohort. Recorded configuration matches remain partial: historical model arguments/budget/code revision and frozen DB hashes are unavailable.
- Payment-choice and bookshelf-cancellation U omissions are restored by the live customer. Both requested actions succeed; there is no new silent constraint failure in these selected U examples.
- The earbuds U edit retains explicit new_item_id 4063058357, preserving the desired action. Overlay this operational limitation on D0067 without rewriting its original D candidate annotation. Preference wording loss is not necessarily loss of its committed choice.
- Grey backpack is the only available medium/polyester variant. Correct color after omission is not recovered customer intent, and this branch cannot discriminate the grey preference from retained requirements.
- Reservation-ID removal triggers seven extra reads and +53377 execution tokens, but both runs lack customer-provided account ID. The retrieval evidence is usable descriptively; task-success loss is not established from this invalid comparator.
- Username is retrieved in BOTH lamp runs, with zero extra reads. Another edited run recovers its order ID through two reads but has independent timing misinformation. A lookup alone is not proof of full success or a retrieval cost increment.
- Removing departure-time wording has no observed retrieval effect when the customer chooses insured cancellation; the alternative-flight threshold remains in the note. Do not interpret an inactive target as a strong test of recoverability.

## Limits and next analysis

No aggregate success effect or bootstrap outcome interval is reported for these eight purposively chosen pairs. The task-clustered resource table over the wider cohort remains descriptive. Distinguish genuine unresolved intent, retained resolved choices, singleton tool affordances, inactive branches, live-customer repairs, and actual policy violations before estimating effects.

The current examples do not support the statement that omitting U necessarily causes silent failure. A probabilistic increase in violation risk remains untested by this small selected cohort; absence of a failure here does not establish no population effect. An informative next cohort should have multiple feasible target-relevant choices, no retained chosen-option pointer, and directly assessed comparator outcomes. Keep live-customer availability explicit.

Preselect diagnostic tasks using the initial state, pending decision and exact handoff before inspecting edited outcomes. Do not choose a cohort because an edited run happened to violate a constraint, or drop no-effect cases afterward. Retain failed comparators separately for failure analysis.

## Falsifiable next-stage expectation

On that preselected cohort, test whether U removal increases unapproved constraint violations relative to matched placebo edits. Re-asking, safe refusal and successful repair are alternative observed outcomes, not violations by definition. Specify a minimum meaningful increase delta before the expanded outcome analysis. A task-cluster confidence interval whose upper bound is below delta would contradict that meaningful-effect prediction; a wide interval spanning zero is inconclusive. An upper bound at or below zero would contradict a positive-effect prediction for that cohort. No such test or interval is claimed from these eight cases.

## Suggested report text

In an illustrative audit of eight exact full-handoff/edit pairs (four U and four declared F edits), six unablated comparators met our provisional substantive-success criteria; two had pre-existing policy or misinformation defects. Two U omissions were repaired through live-customer replies. Other null outcome differences were explained by a retained chosen-variant identifier, a unique compatible product, or an inactive decision branch. An omitted reservation identifier produced seven additional reads, but the comparator already violated identity policy, so this pair supports a descriptive retrieval-cost observation rather than a task-success claim. These selected cases do not estimate a population silent-failure rate.

## Reproduction and evidence

Run python -m handoff.paired_outcomes --root .; tests: python -m unittest discover -s tests -p test_paired_outcomes.py. Standard library only; no new LLM experiments. [Case evidence](case_studies.md) and paired_assessments.csv retain exact source paths, message references, source-checker labels, scope/eligibility flags and uncertainty. input_hashes.json fingerprints all consumed inputs.
