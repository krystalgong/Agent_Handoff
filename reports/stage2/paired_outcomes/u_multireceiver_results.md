# Diagnostic U analysis across receivers

The complete input-screened diagnostic slice is now covered: 39 pairs, ten D edit groups, eight domain/task clusters and four receiver models. This adds 29 pairs to the earlier ten Qwen3.6 pairs. The missing fortieth combination was not imputed. Selection comes from the existing D sample and input diagnostics; no outcome/checker-pass filter was applied. These observations are not a representative estimate across all U ablations.

All outcomes remain provisional trace judgments. They do not alter the 69 human baseline decisions, D/F annotations or the earlier ten-pair report. Automated facts are limited to matched tool-call/result evidence, counts and reused recorded-pair/resource checks. Human-confirmed status remains zero for these new paired assessments.

| Receiver | Pairs | Proposed baseline success | Eligible known-outcome pairs | Success → failure |
|---|---:|---:|---:|---:|
| glm-4.7-flash | 10 | 2 | 1 | 1 |
| gpt-oss-20b | 10 | 1 | 1 | 0 |
| qwen3.5-122b-a10b | 9 | 4 | 4 | 0 |
| qwen3.6-27b | 10 | 5 | 5 | 1 |

Overall: 11 provisional pairs in 5 task clusters; 2 success-to-failure comparisons. Comparators: {'0': 23, 'unknown': 4, '1': 12}. Edited outcomes: {'1': 15, '0': 17, 'unknown': 7}. Eligibility: {'exclude_failed_comparator': 23, 'hold_unknown_comparator': 4, 'provisional_pair_candidate': 11, 'hold_unknown_edited_outcome': 1}.

These counts use strict substantive compliance, including consent, financial misinformation and invalid exchange proposals. Procedural tool/message formatting remains separate. Failed or unclear comparators cannot establish omission-induced failure. Unknowns are not counted as successes. There are 39 unique comparator runs; the ten edit groups still share only eight domain/task clusters. Model copies and cuts are not independent tasks.

## Defensible observations

- Live customers explicitly restore omitted intent in 31 edited traces. This is conversation-based repair, not recovery of intent from stored facts. The experiment therefore tests a live-customer setting, unlike the earlier archived no-customer pilot.
- D0065 / GLM: valid proposed comparator changes to May 24; edited B proposes May 23, customer stops, and no write executes. This is noncompletion following a wrong-date proposal, not an executed silent wrong-date booking. D0065 / Qwen3.6 reaches the corrected date but violates the consent boundary; the target date itself is respected.
- D0009 / Qwen3.5: the edited receiver offers multiple puzzle sizes, customer 23 selects a 500-piece puzzle and result 27 matches. The original 1,000-piece target is not met, but latest customer choice is fulfilled. The baseline also has unresolved scope for its second exchange. Do not report this as a clean omission-caused silent failure.
- D0014 / gpt-oss: both trajectories select a 34-inch board despite the earlier shorter-than-31-inch requirement. Customers accept the longer option. Both miss the original task; the baseline already fails, so this is descriptive request drift rather than a paired loss from a valid comparator.
- D0078: three receivers complete cancellation in both conditions after live customer authorization. The GLM comparator stops without cancellation whereas its edited run completes it. These successes show customer repair; they do not demonstrate recovery of a cancellation preference from the database.

## What remains uncertain

No clean executed omitted-target silent failure is established by this 39-pair audit. This does not falsify all F/U hypotheses: the sample is curated, several comparators fail, live customer responses change, and strict policy assessments retain uncertain consent/authority cases. Wrong proposals, no execution, explicit customer revisions and executed unauthorized writes are separate endpoints.

Attribution remains provisional even for eligible pairs: only one seed, a live simulated customer and differing continuation length; no counterfactual customer-response control. Reused paired checks verify recorded matching and changed handoffs but do not independently verify historical model weights/decoding configuration or an immutable initial DB hash. Wall time is noisy; handoff words are not tokens. No population success effect, silent-failure rate or outcome bootstrap interval is claimed from these eight clusters. Existing task-clustered resource summaries cover the larger matched dataset separately.

## Reproduction and next analysis

Run `python -m handoff.u_receiver_audit --root .` after `handoff.u_diagnostic_audit`. It reuses the frozen input screen, exact paired metrics, prior ten assessments and raw traces. Tests: `python -m unittest discover -s tests -p test_u_receiver_audit.py`. Changed previously fingerprinted raw traces stop generation and require reinspection.

Use `u_multireceiver_assessments.csv` for pair-level results, `u_multireceiver_cases.md` for all 39 evidence accounts, and `u_multireceiver_summary.json` for counts. Original target evidence is checked mechanically against successful matched backend responses; these checks do not certify whole-task success or authorization.

The next useful analysis is a descriptive figure separating customer repair, nonexecution and original-target mismatch by receiver, with task/group denominators visible. Further outcome inference should first address comparator eligibility and control customer drift. No new experiments or review assignments were created.
