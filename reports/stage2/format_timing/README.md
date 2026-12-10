# Structured versus free-form handoffs and timing

Existing seed-311 cross-sample executions only. This is a new offline matched analysis, not new LLM experiments or human adjudication. Original scores, traces, annotations and review decisions are unchanged. Every outcome below is the automatic checker endpoint.

## Main findings

- **RQ2: no demonstrated checker-pass advantage for structure.** Structured minus free-form is -1.67 [-4.52, +1.25] percentage points on 1255 pairs. This interval does not establish equivalence or absence of a meaningful performance difference.
- **Structured handoffs use fewer recorded execution resources on average.** Token difference -4663.43 [-6948.70, -2271.42]; read-call difference -0.49 [-0.63, -0.36]. Smaller resource totals can partly reflect different outcomes or earlier termination, so this is not automatically a quality-preserving efficiency improvement.
- **Pre-commit has an exploratory free-form advantage.** In the constant 196-group cohort, free-form passes 91.84% versus 85.20% for structured; the format gap is -6.63 [-12.56, -1.09] pp. However, all three pooled timing-interaction intervals include zero or touch zero. These results do not clearly establish that the format effect changes with timing.
- **Task progress matters for interpreting RQ3.** Full-history checker passes rise from 50.26% early to 90.77% at pre-commit on the same 195 controlled groups. Higher late-stage performance is therefore not specific to written handoffs; it does not by itself show which information must survive at each stage.
- **Complete-case coverage differs from the broad cohort.** Complete timing groups by domain: {'airline': 63, 'retail': 117, 'telecom': 16}. The timing conclusions primarily concern airline/retail continuations and should not be generalized to all domains.

## Direct format comparison

1255 exact free-form/structured pairs across 106 domain/task clusters; all attempts retained, with no conditioning on B success. Stage coverage: {'early': 421, 'mid': 417, 'pre_commit': 417}. 16 format units are excluded: {'missing_free_form': 7, 'missing_structured': 9}. Positive checker differences favor structured handoffs; negative resource differences mean structured uses less.

| Metric | Measured pairs / tasks | Free-form mean | Structured mean | Structured − free-form [95% task-cluster CI] |
|---|---:|---:|---:|---|
| checker | 1255 / 106 | 65.26 | 63.59 | -1.67 [-4.52, +1.25] |
| tokens | 1224 / 106 | 75,299.45 | 70,636.01 | -4663.43 [-6948.70, -2271.42] |
| reads | 1255 / 106 | 3.61 | 3.12 | -0.49 [-0.63, -0.36] |
| questions | 1255 / 106 | 1.65 | 1.56 | -0.10 [-0.19, -0.01] |
| repeated_lookups | 1255 / 106 | 1.15 | 0.77 | -0.38 [-0.47, -0.29] |
| tool_calls | 1255 / 106 | 5.17 | 4.67 | -0.50 [-0.66, -0.34] |
| seconds | 1255 / 106 | 204.85 | 192.01 | -12.84 [-22.48, -3.41] |

Checker rates are percentages and differences percentage points; token/count/second metrics use their native units. Each resource contrast retains only pairs with both measurements; missing token usage and known unsaved empty-output resamples are not treated as zero. Token totals concern recorded execution calls, excluding handoff writing and intake.

![Direct format comparison](10_direct_format.png)

Figure: mean paired structured-minus-free-form checker and execution-token changes, with 95% task-clustered percentile bootstrap intervals. Receiver subgroups have different available compositions; this is not an experimentally isolated receiver or writer-quality effect.

## Timing interaction on the same conversations

The primary timing cohort has 196 conversation–receiver groups from 51 source conversations and 43 tasks. Every group contains distinct early, mid and pre-commit cuts, with both handoff formats and strictly increasing saved prefix lengths. The same groups appear at every stage; missing or collapsed cut aliases are not duplicated to manufacture three stages. This complete-case cohort may favor longer conversations and is not the whole cross sample.

| Stage | Groups / tasks | Free-form checker % | Structured checker % | Format advantage [95% CI], pp |
|---|---:|---:|---:|---|
| early | 196 / 43 | 48.98 | 49.49 | +0.51 [-7.18, +8.79] |
| mid | 196 / 43 | 51.02 | 53.57 | +2.55 [-5.70, +11.11] |
| pre_commit | 196 / 43 | 91.84 | 85.20 | -6.63 [-12.56, -1.09] |

We test timing dependence directly using a within-group difference of differences: (structured − free-form) at the later stage minus that gap at the earlier stage. A positive value means structure gains relative to free-form later. Comparing whether separate stage-specific intervals include zero is not an interaction test.

| Stage contrast | Format × timing interaction [95% CI], pp |
|---|---|
| mid_minus_early | +2.04 [-11.28, +13.97] |
| pre_commit_minus_early | -7.14 [-17.68, +2.72] |
| pre_commit_minus_mid | -9.18 [-18.59, +0.00] |

![Format by timing](11_format_timing.png)

Receiver-specific stage estimates and interaction contrasts are in complete_format_by_stage.csv and format_timing_interactions.csv. These and the three pooled timing contrasts are exploratory percentile intervals, with no multiplicity correction, equivalence margin, or omnibus interaction test. An interval including zero is uncertainty, not proof of equal effects.

## Full-history controls and task progress

195 groups / 43 tasks also have full-history B at all three stages. This constant nine-execution cohort (three conditions × three stages) is used for all full-control comparisons. Full-history is a reference condition, not a human-validated upper bound; source conversations remain selected for original A success.

| Stage | Full-history checker % | Free-form checker % | Structured checker % | Free-form − full [95% CI], pp | Structured − full [95% CI], pp |
|---|---:|---:|---:|---|---|
| early | 50.26 | 48.72 | 49.23 | -1.54 [-9.04, +6.38] | -1.03 [-8.65, +7.58] |
| mid | 58.46 | 50.77 | 53.85 | -7.69 [-15.89, +0.00] | -4.62 [-12.82, +3.54] |
| pre_commit | 90.77 | 91.79 | 85.13 | +1.03 [-2.56, +4.66] | -5.64 [-12.09, -0.51] |

![Timing with full-history controls](12_full_history_timing.png)

within_conversation_timing.csv shows later-minus-earlier changes within each condition. full_controlled_interactions.csv shows whether each written-minus-full gap changes with stage; this helps distinguish changes shared by all continuations from changes specific to the written-handoff conditions. It is still an observational contrast over naturally changing context, not a randomized causal effect of handoff timing.

## Interpretation and limits

Use the direct paired format contrast for RQ2 and the complete-cohort interaction for RQ3. Available-by-stage results are a sensitivity table only, because their conversation compositions differ. Do not promote the strongest receiver/stage cell to the primary conclusion after inspecting it.

Early/mid/pre-commit are positions among write-free eligible boundaries in the original conversation, not elapsed-time bins or all phases of task execution. All cuts precede the original agent’s first write/terminal action; longer prefixes can contain more resolved choices, customer authorization and tool facts. Later execution has less work left, so reduced remaining tokens or higher pass rates do not alone mean timing improved handoff quality.

Structured and free-form notes were written separately and can contain different information and lengths. The comparison measures a format/content package, not pure formatting. Live customers can restore omitted intent or change requests after the cut. Checker passes do not establish authorization or substantive success; use the existing human/trace audits separately. No original A-failure continuations are added here.

Recorded model/user/judge identifiers, grace/stop settings, prompt version and writer are checked for known mismatches within pairs and complete groups. Missing values remain unknown; historical weights, full decoding arguments, immutable initial DB hashes and serving revisions are not independently verified. The source scored table is used rather than rerunning or replaying the environment.

Intervals reuse handoff.analyze.boot_ci: 2000 percentile bootstrap resamples of domain/task clusters, with all writers, receivers and cuts of a task resampled together. Means are run-weighted, not task-equal or benchmark-population estimates. Multiple receiver/stage/metric contrasts are exploratory; no corrected significance or equivalence claim is made.

## Files and reproduction

- matched_format_pairs.csv: exact source run paths and paired metric deltas; excluded_format_pairs.csv: excluded matches.
- direct_format_summary.csv: overall and receiver contrasts; available_stage_summary.csv: unmatched-across-stage sensitivity.
- complete_timing_pairs.csv and complete_format_by_stage.csv: constant-stage population; format_timing_interactions.csv: direct differences of gaps.
- controlled_timing_pairs.csv, full_controlled_timing.csv, within_conversation_timing.csv and full_controlled_interactions.csv: full-history controls.
- summary.json: coverage and limitations; manifest.json: source/code/output fingerprints.
- Figures 10–12: PNG, PDF and SVG exports, without embedded titles/subtitles/footer commentary. Axis and legend labels remain.

```bash
MPLCONFIGDIR=/tmp/agent-handoff-format-timing-mpl /fs/cml-scratch/andyxu55/miniconda/envs/watermark_eval/bin/python -m handoff.format_timing --root .
python -m unittest discover -s tests -p test_format_timing.py
```

## Figure downloads

| Figure | PNG | PDF | SVG |
|---|---|---|---|
| Direct format | [PNG](10_direct_format.png) | [PDF](10_direct_format.pdf) | [SVG](10_direct_format.svg) |
| Format × timing | [PNG](11_format_timing.png) | [PDF](11_format_timing.pdf) | [SVG](11_format_timing.svg) |
| Full-history timing controls | [PNG](12_full_history_timing.png) | [PDF](12_full_history_timing.pdf) | [SVG](12_full_history_timing.svg) |
