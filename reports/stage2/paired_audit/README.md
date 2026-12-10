# Stage-2 executed-pair audit

All 3352 single-edit runs at seed 311 are joined using the existing loss_table.SINGLE condition map and exact (cut, writer, receiver, seed) keys. No agent runs or original decisions are changed.

## Coverage

{
  "seed": "311",
  "candidate_edits": 3352,
  "matched_pairs": 3341,
  "excluded_pairs": 11,
  "recorded_pair_checks_pass": 3341,
  "families": {
    "U_repair": 352,
    "F_removal": 419,
    "U_removal": 1093,
    "placebo": 1477
  },
  "exported_snapshot_pairs": 3341,
  "snapshot_source_matches": 3341,
  "F_sample_edited_runs": 73,
  "both_outcomes_in_F": 3,
  "additional_comparators_with_supported_issues": 2,
  "executed_D_links": 473,
  "provisional_success_pair_candidates": 0,
  "human_validated_success_pairs": 0,
  "edit_validity_counts": {
    "unknown_not_linked_to_executed_edit": 2868,
    "candidate": 170,
    "hold_unknown": 98,
    "exclude_pending_remediation": 205
  },
  "complete_saved_usage_pairs": 3262,
  "configuration_fully_verified": false,
  "initial_database_hash_verified": false,
  "bootstrap_cluster": "domain/task_id",
  "bootstrap_reps": 2000
}

## What the checks establish

The executed handoff export is read from each run-side .txt, keeping internal Markdown separators. Both snapshots are compared with the current base/edit source and the recorded ablation metadata. Prefix messages, policy, canonical task hash, runtime-rules hash, recorded model/configuration fields and latest-customer source are compared. D judgments are linked only when the exact reviewed text pair matches BOTH exported snapshots.

The saved task and read-only prefix describe intended initialization; no frozen base-database hash is available. Model arguments, execution budget, weights revision and code revision were not preserved in run metadata. Recorded-pair checks passing therefore does not mean the entire configuration or database identity has been independently verified. Current YAML is not evidence of historical settings. The exported handoff is not an API request dump.

Generator code ablate_facts.build constructs each edit from the original note/structured object independently. A declared target and source match verify the planned manipulation, not semantic single-group removal. D collateral/residual/marker flags remain necessary. A target can also survive through a resolved item ID or latest customer message; a failed literal match is NOT evidence of absence.

## Outcome eligibility

The 69 human-reviewed E runs use full context, not the corresponding note/struct comparator. They are not used to approve these baselines. F outcomes are linked only by exact run path and remain provisional trace assessments. Unknown or failed comparator outcomes cannot support success-loss claims. provisional_success_pair_candidate additionally requires both F endpoints known, a successful unablated comparator, a clean sampled D judgment with exact executed-text match, and all recorded pair checks. It is NOT a human-validated cohort.

Two clean sampled D edits also have assessed edited outcomes: F0030/D0118 and F0104/D0014. Focused inspection of their exact unablated comparators finds existing defects: the first invents delivery of a return label on a credit-card statement (38), while the second invents skateboard variants/prices before looking at a catalog (14). Both also have original-versus-revised specification conflicts. Those omissions cannot be claimed to turn a substantively correct baseline into a failure. Additional comparator issue notes are recorded in paired_metrics.csv without overwriting E/F judgments.

## Resource contrasts

Delta = edited minus unablated. Positive execution-token/read/tool/time deltas mean added cost; positive handoff_words_saved means a shorter handoff. Handoff TOKEN savings were not logged and remain unknown; words are never relabeled as tokens. Execution token deltas are held unknown for incomplete saved usage or unsaved empty-response retries. Wall time is noisy under shared GPU serving.

resource_summary.csv reports measured resource contrasts for pairs passing recorded checks, separately for U, F, placebo and repair conditions. This table includes unreviewed edits and edits with known D flaws; it describes executed CONDITION LABELS, not a semantically clean single-fact cohort. The F/U labels also remain subject to the A annotation audit and are not independent proof of recoverability. Resource reductions may result from earlier failure or termination rather than improved efficiency. Intervals reuse analyze.boot_ci with 2000 task-cluster resamples by default, clustering all writers/receivers/cutoffs of the same domain/task together. They describe this available execution cohort; they do not validate outcomes, compare U/F composition as randomized groups, or establish aggregate causal success effects. The customer remains live: resource deltas include potentially different post-handoff conversations, not just backend retrieval.

| Condition | Pairs passing recorded checks | Median handoff words saved | Median execution-token delta (n measured) | Mean read-call delta [95% task-cluster CI] |
|---|---:|---:|---:|---:|
| note-U | 589 | 6.0 | 986.0 (575) | +0.12 [-0.06, +0.29] |
| note-F | 273 | 3.0 | 4742.0 (265) | +0.96 [+0.42, +1.52] |
| note-placebo | 591 | 11.0 | -27.0 (571) | +0.03 [-0.09, +0.14] |
| note+U | 352 | -17.0 | 79.0 (341) | -0.06 [-0.21, +0.11] |
| struct-U | 504 | 9.0 | -11.0 (494) | +0.02 [-0.14, +0.19] |
| struct-F | 146 | 7.0 | 257.0 (144) | +0.45 [+0.10, +0.81] |
| struct-placebo | 886 | 10.0 | -39.5 (872) | +0.19 [+0.06, +0.32] |

## Reproduction

python -m handoff.paired_audit --root . --seed 311 --bootstrap-reps 2000

python -m unittest discover -s tests -p test_paired_audit.py

Standard library only; no GPU/model/API calls. CSVs retain exact run/source links, unknown measurements, D/F eligibility and checker diagnostics. input_hashes.json fingerprints every consumed source; regenerate this audit after upstream source changes.
