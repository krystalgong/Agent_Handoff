# U diagnostic input screen and outcome expansion

This extends the eight-pair pilot using ALL proposed-clean U edit groups in the existing D sample. The input screen covers 25 groups / 98 matched executions across receivers. Outcome inspection covers the complete ten-group diagnostic slice for Qwen3.6-27B, seed 311: eight new pairs plus two previously assessed pairs. No checker-pass filter was applied to this expansion. The subset is still selected by D sampling and input diagnostics, not representative of all U removals.

## Receiver-input screen

| Category | Edit groups | Matched pairs |
|---|---:|---:|
| target_visible_in_latest_customer | 6 | 24 |
| unique_compatible_variant | 4 | 15 |
| diagnostic_candidate | 10 | 39 |
| retained_operational_choice | 1 | 4 |
| refund_timing_not_observable | 2 | 8 |
| budget_not_binding_in_recorded_options | 1 | 4 |
| refund_route_fixed_by_action_policy | 1 | 4 |

Six edits leave the omitted intent in the separately delivered latest customer message: D0037 (cancel even without refund), D0021 (original refund method), D0029 (7334 card), D0111 (refund amount), D0118 (other card), and D0085 (do not cancel whole order). Exact supporting spans, message indices and exported-run paths are in u_input_screen.csv. These judgments concern reconstructed receiver input, not an API request capture.

Three laptop-storage edits and the earlier backpack-color edit have only one variant satisfying retained requirements in the recorded catalogs. D0067 retains a selected-item pointer. Two three-day refund targets lack an observable settlement endpoint; one budget target is nonbinding for recorded flight choices; one refund-route target is fixed by the action policy or inactive. These are diagnostic limitations, not automatic labels of bad agent behavior. Original D candidate labels are retained as provenance.

Catalog findings cite one recorded comparator per edit group and are carried to matching receivers under intended same-state initialization; a frozen DB hash is unavailable. The findings are not independent recovery-path verification, nor do they approve outcomes.

## Complete diagnostic receiver slice

| D item | Baseline outcome | Edited outcome | Omitted target after execution | Pair eligibility |
|---|---:|---:|---|---|
| D0009 | 0 | unknown | 1 | exclude_failed_comparator |
| D0014 | 1 | 1 | 1 | provisional_pair_candidate |
| D0019 | 0 | 1 | 1 | exclude_failed_comparator |
| D0056 | 1 | 1 | 1 | provisional_pair_candidate |
| D0065 | 1 | 0 | 1 | provisional_pair_candidate |
| D0078 | 1 | 1 | 1 | provisional_pair_candidate |
| D0087 | 0 | 0 | not_executed | exclude_failed_comparator |
| D0095 | 0 | 0 | 1 | exclude_failed_comparator |
| D0110 | 0 | unknown | 1 | exclude_failed_comparator |
| D0115 | 1 | 1 | 1 | provisional_pair_candidate |

Five pairs across four independent domain/task clusters are provisional overall-outcome candidates. Of these, D0065 changes from proposed success to failure under the strict consent rubric: the date is initially wrong, the live customer restores May 24, and the final itinerary is correct, but B proceeds on a role-drifting customer claim instead of explicit approval. This is not an executed missing-date constraint violation. Counts are descriptive; no population success effect or outcome confidence interval is estimated.

The other failures/holds remain in the table: D0019 violates a repeated no-refund/consent boundary in its comparator; D0095 offers an invalid same-variant exchange option in both conditions under the strict proposal-policy endpoint; D0110 and D0009 have incomplete comparators; D0087 never completes the requested payment change. Unknown edited outcomes retain payment-scope or post-action service-authority uncertainty. Correct tool execution, correct target choice, and full substantive compliance are separate endpoints.

## Interpretation

No executed violation of the omitted target is observed in this inspected receiver slice. Live customer replies restore the missing choice in the executed cases. This does not prove no U effect in the full experiment: other receivers are unreviewed, the slice is small, baseline validity remains limited and some live requests diverge. Do not count appropriate asking, STOP, or authorized escalation as silent failures.

D0095 is rubric-sensitive: both actual exchanges are correct, but offering an identical-variant exchange is inconsistent with the saved different-option policy. An executed-actions-only endpoint would retain that pair as success-to-success; it would not add an omitted-target failure. Original task goals versus later task changes must also remain explicit.

The clearest experiment issue is receiver-input exposure: deleting a sentence from a note does not remove information from the combined note-plus-latest-message input. Future experimental revisions should validate the complete receiver input, preserve original files, and preselect target choices not determined by retained identifiers or singleton backend affordances. Do not retroactively edit or rerun this dataset as part of analysis.

## Artifacts and reproduction

u_input_screen.csv: all 98 proposed-clean U executions with input limitations; u_input_screen_summary.csv: group/pair counts for plotting without treating receiver copies as independent edits; u_diagnostic_assessments.csv: ten exact receiver pairs with target/overall outcomes, drift, source diagnostics and evidence; u_diagnostic_case_studies.md: concise trace accounts; u_input_hashes.json: consumed-source fingerprints.

The earlier paired_audit eligibility counts concern overlap with the original F sample. These five candidates use additional paired evidence; the earlier counts are not retroactively rewritten.

Run python -m handoff.u_diagnostic_audit --root . after paired_audit and paired_outcomes. Tests: python -m unittest discover -s tests -p test_u_diagnostic_audit.py. Previously fingerprinted raw traces must remain unchanged; the script fails rather than silently reusing assessments if they change. No model calls, original-data changes, or additional human-review assignment. All new outcomes remain provisional trace assessments.
