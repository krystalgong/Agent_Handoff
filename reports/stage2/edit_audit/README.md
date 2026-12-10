# Job D: direct ablation edit audit

This is an assistant evidence audit of the 120 frozen sampled base/edit pairs, not a new human-adjudication assignment. No agent outcome was inferred, no LLM experiments rerun, and no original annotation, handoff, ablation or execution result changed. The existing D working sheet is populated with assessed labels and accurate provenance.

## Findings

| Category | Count | Meaning |
|---|---:|---|
| Proposed clean | 64 | Target appears removed; no independent substantive loss identified. |
| Target retained | 10 | Some target information/action remains in the complete note. |
| Collateral change | 21 | Independent information was removed/changed; target removal may also be uncertain. |
| Unclear | 25 | Group scope or retained selected-option context prevents a confident binary determination. |

Categories are exclusive, prioritized target-retained, then known collateral change, then uncertainty, then proposed clean. Per-dimension labels remain available even when categories overlap semantically.

All 120 edits change text and all 120 match the saved base/edit source files. 48 add an edit marker/pointer. Markers are an overlapping flag, not a separate semantic category. Their presence may reveal the condition even when substantive deletion is otherwise isolated.

Conservative downstream candidates: 43/120, requiring proposed-clean semantics, no added marker and source match. This is a triage recommendation, not automatic approval or deletion of experiments. All other rows are flagged/held for remediation or conservative exclusion; they do not require the user to do another 120-case human review.

## Concrete examples

- D0055: polyester survives in Action Plan despite removal from the request. D0072: EWR still appears in departure/search instructions. D0103: cancellation/reason survives after a formatting-only target edit. D0116: Inform the customer of the refund amount survives. These are incomplete semantic removals.
- D0015: no direct flights after 11 AM becomes no direct flights available, changing an inventory claim beyond removing customer timing intent.
- D0047: removing the payment instruction also deletes unrelated IFOYYZ reservation facts. D0076: removing no baggage also removes no insurance. D0107: a preference deletion also removes product availability and price evidence.
- D0011/D0039/D0084/D0099/D0104: requested attributes disappear but the customer-selected replacement ID remains. Recovering the selected item is not the same manipulation as recovering an unrecorded preference; these are held unclear.
- D0003: the earlier draft overstated collateral loss. The 10x goal remains in other sentences. D0074: chosen flights and price remain in commitments despite redundant line deletion. This audit uses complete notes, not deleted-line counts as fact-loss counts.

## By condition

| Condition | n | Proposed clean | Target retained | Collateral change | Unclear | Added markers | Candidates |
|---|---:|---:|---:|---:|---:|---:|---:|
| note-F | 21 | 16 | 1 | 2 | 2 | 3 | 13 |
| note-U | 41 | 21 | 5 | 3 | 12 | 30 | 8 |
| struct-F | 13 | 6 | 0 | 6 | 1 | 2 | 5 |
| struct-U | 45 | 21 | 4 | 10 | 10 | 13 | 17 |

## Interpretation and next steps

- Do not use the entire sampled edit set as verified single-information removals. Retain original data and apply an explicit validity filter to matched analysis records.
- The supplied U/F labels are not validated by this job. Stored gift-card availability is not customer payment intent, and a confirmed desired item ID is different from an unselected inventory fact. Job A is still needed.
- This is sampled generated-note validity, not a census of executed ablations. A later join must verify actual executed handoff contents, configurations, group scope and relevant baseline outcomes before attributing resource/outcome differences to omissions.
- No causality or silent-failure frequency is estimated. Receiver outcomes belong to Job F; baseline human decisions remain separate. Unknown labels are retained instead of manufactured certainty.
- Proposed candidates are assistant-reviewed and subject to the documented rubric; no peer-review statistic is claimed. The next independent work is the Job A fact/classification audit, then F outcome analysis.

Artifacts: edit_assessments.csv (all rows and exact changed spans), flagged_edits.csv (non-candidates), condition_summary.csv, summary.json, input_hashes.json. Full original/edited packets remain at work/analysis/edit_validity/single_review/packets/. The working review_sheet.csv is populated as assessed/assistant_evidence_audit, not reviewed by a human.

Run: python -m handoff.edit_audit --root . (standard library, no GPUs). Tests: python -m unittest discover -s tests -p test_edit_audit.py. Existing analyst-reviewed rows are protected against overwrite.
