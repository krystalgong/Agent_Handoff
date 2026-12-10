# Consolidated Stage-2 analysis

Prepared December 7, 2026. This report consolidates existing audits and saved runs; no experiments were rerun and no original judgments were changed. Figures are available as PDF/SVG for the paper and PNG for previews. All numbers below concern Stage 2, not the archived 15-scenario / 695-ablation midterm pilot.

The strongest results are evaluation validity and observed resource contrasts. Goal completion alone overstates compliant success in the reviewed baseline sample. Recoverable-fact-labeled removals are associated with extra reads in the available paired runs, but semantic labels and successful task completion are not established for the entire cohort. In the inspected U subset, live customers often restate omitted intent; these observations do not establish omission-induced silent failures.

## Coverage and evidence levels

| Analysis | Denominator | Evidence and limits |
|---|---:|---|
| E: baseline review | 69 cases / 46 tasks | Andrew’s single-analyst reviewed decisions; selected stratified sample; full-context executions, not automatic validation of note/struct controls |
| A: fact audit | 425 facts / 54 tasks | Provisional semantic audit; 32 flagged; 0 recovery paths replayed |
| D: edit audit | 120 edit groups | 43 proposed candidates, 52 excluded, 25 held; provisional semantic judgments |
| F: outcome audit | 120 runs / 42 tasks | Purposive sample including 60 automatically silent-flagged runs; not a population success/silent-failure estimate |
| Executed resource pairs | 3341 matched / 3352 candidate edits | 11 lack an exact unique comparator; 3262 complete saved token-usage pairs |
| Diagnostic U outcome pairs | 39 pairs / 10 groups / 8 tasks | Provisional trace judgments across four receivers; 11 eligible pairs / 5 task clusters |

These samples overlap and have different selection rules. Do not sum their counts, treat receiver copies as independent tasks, or pool them with the older airline pilot. E human review, A/D/F provisional trace audits, matched backend evidence and automatic diagnostics are different evidence levels.

## Baseline completion and compliance

![Baseline completion and compliance](baseline_completion_compliance.png)

Figure 1. Every bar has the same 69-case denominator (46 tasks). Counts include all unclear outcomes. “Goal + substantive compliance” respects customer constraints, authorization, identity, payment and factual/policy correctness. “Goal + all compliance” additionally includes procedural tool/message rules. Only the checker bar is an automatic verdict. No confidence intervals or population rates are inferred from this selected single-analyst review sample.

| Endpoint | Yes | No | Unclear | Yes / all 69 |
|---|---:|---:|---:|---:|
| Automatic checker | 32 | 37 | 0 | 46.4% |
| Goal completion | 41 | 22 | 6 | 59.4% |
| Goal + substantive compliance | 27 | 32 | 10 | 39.1% |
| Goal + all compliance | 15 | 50 | 4 | 21.7% |

The 41 goal completions and 27 substantive successes answer different questions; the 15 fully compliant successes apply a stricter procedural endpoint. Unknowns remain in the denominator. These are descriptive sample fractions, not benchmark-wide success rates.

| Human endpoint | Comparable cases | Checker passes / review fails | Checker fails / review passes | Unclear review |
|---|---:|---:|---:|---:|
| Goal completion | 63 | 2 | 11 | 6 |
| Goal + substantive compliance | 59 | 8 | 4 | 10 |
| Goal + all compliance | 65 | 18 | 2 | 4 |

These are endpoint-specific disagreements, not a universal checker error rate: the checker and compliance endpoints do not necessarily implement identical rubrics. Inspect [case-level evidence](../checker_audit/reviewed_cases.csv) before characterizing a particular case as a false positive/negative. Reviewed failures comprise 17 agent-error, five simulator-stop, seven other-simulator and three unclear-cause cases; they are not all failures induced by handoff loss.

## Paired execution resources

![Paired resource costs](paired_resource_costs.png)

Figure 2. Means and 95% percentile intervals are copied from the existing 2,000-resample bootstrap clustered by domain/task, keeping writers, receivers and cuts from the same task together. Each point is edited minus the matching unablated note/struct execution. Handoff savings reverse that sign (unablated minus edited). Per-metric measured pair/task denominators appear above each point. All matched attempts are included, including failed or unreviewed outcomes and edits with known semantic flaws. Handoff savings are words; tokenizer-based handoff-token savings were not recorded.

| Condition | Matched pairs / tasks | Mean words saved | Mean execution-token Δ [95% CI]; n | Mean read Δ [95% CI] | Mean all-tool Δ [95% CI] |
|---|---:|---:|---|---|---|
| note-U | 589 / 46 | 8.51 | 3,638 [1,227, 6,059]; 575 | 0.12 [-0.06, 0.29] | 0.19 [-0.03, 0.38] |
| struct-U | 504 / 46 | 10.60 | 2,101 [-70, 4,198]; 494 | 0.02 [-0.14, 0.19] | 0.01 [-0.18, 0.22] |
| note-F | 273 / 17 | 4.73 | 7,511 [4,101, 10,216]; 265 | 0.96 [0.42, 1.52] | 1.02 [0.52, 1.56] |
| struct-F | 146 / 16 | 9.03 | 3,145 [-62, 6,594]; 144 | 0.45 [0.10, 0.81] | 0.32 [-0.06, 0.69] |
| note-placebo | 591 / 52 | 13.01 | 1,716 [-70, 3,475]; 571 | 0.03 [-0.09, 0.14] | 0.13 [-0.01, 0.26] |
| struct-placebo | 886 / 54 | 10.31 | 1,909 [453, 3,488]; 872 | 0.19 [0.06, 0.32] | 0.17 [0.01, 0.32] |
| note+U | 352 / 39 | -16.30 | -589 [-2,681, 1,803]; 341 | -0.06 [-0.21, 0.11] | -0.05 [-0.21, 0.13] |

The F-labeled note and struct removals have positive mean read-call deltas (+0.96 and +0.45) with intervals above zero. Note-F mean execution tokens increase by about 7,511; struct-F has a wide interval spanning zero. Placebo conditions also show resource changes, including positive struct-placebo read/token contrasts. These are descriptive associations within available condition cohorts; differing task composition, unreviewed labels/edits, live customer continuation and early termination prevent a causal F-versus-U or “pure retrieval cost” claim. A smaller execution budget can also reflect a failure that ended sooner.

The token table has 3,262 complete saved-usage pairs and excludes 79 incomplete/unsaved-resample usage pairs from token metrics only. The other resource metrics retain their own measured denominators. API token totals include repeated context/policy/tool definitions across saved model calls. No handoff-token versus execution-token break-even ratio, dollar cost or GPU-hour estimate is fabricated. Timing is retained in [plot data](resource_plot_data.csv) but is secondary because concurrent server load is noisy.

Recorded metadata, prefixes, task/policy/runtime rules, exported handoff changes and source snapshots match for all 3,341 pairs. Historical weights, decoding/budget settings, execution-code revision and immutable initial DB hash were not all frozen. These checks support intended matching; they do not establish fully verified historical configuration or independently replayed DB equivalence.

## U omission behavior and comparison eligibility

![U recovery and outcomes](u_recovery_outcomes.png)

Figure 3. The complete diagnostic U subset has 39 pairs from ten proposed-clean sampled D groups across eight tasks. GLM, gpt-oss and Qwen3.6 have ten each; Qwen3.5 has nine, with no missing combination imputed. Each panel partitions the same pairs differently: target state, customer restatement and eligibility are not successive stages. A customer restatement can precede nonexecution. Original-target mismatch plus an explicit new selection does not alone establish an unauthorized violation. All paired outcomes remain provisional; these are not new human-adjudicated labels.

Of the 39 edited traces, 25 meet the scoped original target in returned state, 12 do not execute the target action, and two mismatch it following an explicit new customer selection. Whole-task success is assessed separately. 31 include live customer restatements of omitted intent. Customer repair is not database recovery of intent.

Comparators: 12 proposed successes, 23 failures and 4 unclear. Eleven pairs have a proposed successful comparator and a known edited outcome; one more successful comparator has an unclear edited outcome. The eleven eligible pairs span five task clusters and include two success-to-failure comparisons, both D0065 in different receivers. They are not two independent tasks.

- **Wrong proposal, no execution (D0065 / GLM):** the full-handoff run changes to May 24; the edit proposes May 23, then the customer stops and no write occurs. This is noncompletion after a wrong proposal, not an executed silent wrong-date booking.
- **Correct target, consent failure (D0065 / Qwen3.6):** the customer restores May 24 and the returned itinerary is correct, but the receiver executes on a role-drifting claim rather than valid approval. Goal/target completion does not establish substantive success.
- **Revised customer choice (D0009 / Qwen3.5):** after omission of the 1,000-piece requirement, customer message 23 explicitly selects a 500-piece puzzle; result 27 matches that new choice. The original target is missed, but the baseline also has unclear consent for its second exchange. This is not a clean silent-failure contrast.
- **Customer repair (D0078):** three receivers cancel in both conditions with explicit live authorization. GLM completes only in the edit because its comparator stops first. Neither pattern proves recovery of a cancellation preference from stored facts.

All source paths, zero-based message indices and case-specific qualifications are in [the 39-pair evidence report](../paired_outcomes/u_multireceiver_cases.md) and [assessment CSV](../paired_outcomes/u_multireceiver_assessments.csv). No clean executed omission-induced target silent failure is established by this inspected cohort; absence here is not a population-wide zero rate. No outcome bootstrap is presented for this curated, uncertain, eight-task slice.

## Annotation and input limitations

The A audit flags 32/425 facts, with overlapping extraction (21), information-type (18) and class (8) concerns. Stored values must not be confused with customer intent or authorization; no Stage-2 recovery-path replay has been performed. The D audit retains 43 candidates, excludes 52 and holds 25 of 120 edits. Candidate status does not guarantee a semantically isolated omission.

The additional U input screen covers 25 candidate groups / 98 receiver executions. Six groups leave intent in the separately supplied latest customer message; four have a unique compatible backend variant; one retains an explicit chosen-item pointer; two lack observable refund-settlement timing; one budget is nonbinding; and one refund route is policy-fixed/inactive. The remaining ten diagnostic groups give the 39-pair outcome slice. A note-only deletion is not necessarily removal from the complete receiver input.

The F audit’s 33 successes / 71 failures / 16 unclear outcomes out of 120 are purposive-sample findings. Its 43 silent-substantive candidates are not a representative silent-failure rate or proof of causal U effects. Do not pool F, E and the 39 U pairs as independent observations or promote automatic flags to confirmed silent failures.

## Paper-ready claims and limits

> In a selected 69-case baseline sample spanning 46 tasks, single-analyst human review identified 41 goal completions, 27 substantive-compliant successes and 15 fully compliant successes, with unresolved cases retained separately. These endpoints differ from the automatic checker’s 32 passes. Across 3,341 matched single-edit executions, resource contrasts indicate that shorter handoffs can coincide with additional execution tokens and backend reads; these contrasts include unvalidated edits and outcomes and are descriptive. A trace audit of 39 diagnostic U-removal pairs across eight tasks found frequent live-customer restatement (31 pairs), twelve target actions not executed, and two original-target mismatches following new customer selections. Eleven comparisons across five tasks were provisionally eligible for overall-outcome comparison. The present evidence does not establish an omission-induced silent-failure effect.

The tested question should remain empirical: whether lost customer intent produces more *unauthorized target actions* than matched controls/placebos, or whether receivers instead ask, decline, recover sufficient context or act correctly without extra cost. Similar authorized outcomes/violation rates and no excess recovery burden in adequately powered, valid matched comparisons would count against the proposed differential effect. Current task drift, comparator failures, sample selection and uncertain labels prevent a definitive test.

The final paper still needs verified citations, explicit status of unresolved comparator judgments and careful distinction between descriptive resource results and causal task-success claims. Controlled customer responses, broader validated tasks, more seeds or additional experiments are design extensions, not results generated here. No peer-review requirement is added.

## Artifacts and reproduction

- Figure 1: [PDF](baseline_completion_compliance.pdf), [SVG](baseline_completion_compliance.svg), [PNG](baseline_completion_compliance.png); [data](baseline_plot_data.csv).
- Figure 2: [PDF](paired_resource_costs.pdf), [SVG](paired_resource_costs.svg), [PNG](paired_resource_costs.png); [data](resource_plot_data.csv).
- Figure 3: [PDF](u_recovery_outcomes.pdf), [SVG](u_recovery_outcomes.svg), [PNG](u_recovery_outcomes.png); [data](u_plot_data.csv).

Run from the repository root using a Python environment with Matplotlib:

```bash
MPLCONFIGDIR=/tmp/agent-handoff-analysis-mpl /fs/cml-scratch/andyxu55/miniconda/envs/watermark_eval/bin/python -m handoff.analysis_report --root .
python -m unittest discover -s tests -p test_analysis_report.py
```

The builder consumes saved summaries and case-level CSVs, checks key denominators, and reuses existing resource intervals rather than recomputing experiments. It writes only this derived report directory. `manifest.json` records source hashes, generating-code hash, runtime versions, HEAD revision (not a claim of a clean working tree) and output hashes. Input source fingerprints are the reproducibility authority for uncommitted work.
