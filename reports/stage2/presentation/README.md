# Presentation figures

Nine title-free 16:9 figures (seven primary views plus two interval-chart backups). Titles, subtitles and bottom commentary are outside the artwork, ready for the slide text or speaker notes. Axis/legend/table labels remain. PNG previews and PDF/SVG vector exports are included. No experiments or original judgments were modified.

## Reading the uncertainty and distributions

- Figures 2, 8 and 9: bar = mean paired change; black capped whisker = 95% percentile bootstrap interval, clustered by domain/task (2,000 resamples). These are uncertainty intervals for the mean, not individual-run ranges. The original horizontal lines through dots were the same kind of confidence intervals; they did not connect models or conditions.
- Figure 5: four automatic checker transitions on matched unablated → ablated runs. Counts and percentages include both starting successes and starting failures; repair/addition conditions are excluded. Unknown/nonbinary checker values would be excluded from the plotted denominator and retained explicitly in the data. Displayed percentages are rounded; exact counts and percentages are in ablation_transition_data.csv. This is not an estimate of omission-caused true failure.
- Figure 6: mean paired checker/read changes by section and receiver; hatching means the 95% task-cluster interval includes zero. Unhatched cells have intervals excluding zero, without correction for multiple comparisons. Exact intervals/counts are in section_heatmap_data.csv. Colors encode signed change, not universally better/worse: extra reads can be appropriate recovery.
- Figure 4: actual per-run paired token/time differences. Black line = median; box = 25th–75th percentiles; whiskers = 5th–95th percentiles. Outlying tail observations are omitted from the graphic, not from resource_distribution.csv. These boxes/whiskers are NOT confidence intervals. They describe the observed distribution, with correlated task/model copies; no independence or inferential claim is made.
- Legend labels: Free-form handoff (`note`) and Structured handoff (`struct`). These are different content/format packages, not a pure formatting intervention.

## Populations and cautions for speaker notes

1. Full-history B: only B bars remain; A is 100% by selection in this matched cross sample. The chart is NOT overall A/B success on all original cases. Counts are 100/100/100/18 by model; original A-failure continuations are unavailable. Three hundred eighteen B runs span 106 task clusters in total.

2. Written versus full: exact seed-311 full/note/struct triple matches from the cross sample, with all B attempts retained. No conditioning on full B passing. Confidence intervals crossing zero do not establish equivalence. Automatic checker outcomes are not all human-validated. Per-model n and tasks are in figure_data.csv.

3. Cross model: identical cuts across all four receivers AND both written conditions within each source row. Different source rows have different conversations; do not describe this as a pure writer-quality effect. Actual independently rewritten shared-prefix crosswrite executions were not available.

4. Time/cost: same triple-match population with metric-specific complete recorded values; token runs with known unsaved resample cost are excluded. Recorded API token totals exclude handoff-writing/intake cost and are not dollar cost. Wall time is sensitive to serving load. Negative Δ means less than full history. Medians can differ in sign from mean effects shown in earlier figures; both can be true for skewed distributions.

5. Individual removals: original single-information-group U/F/placebo condition labels, pooled across writers/receivers. Primary figure 5 uses the audited exact paired_metrics.csv checker transitions; backup figure 8 uses loss.csv checker intervals and resource_summary.csv read intervals. Sample sizes differ by condition (589/504 U, 273/146 F, 591/886 placebo for free-form/structured). The audit found semantic edit/label flaws; this is an all-attempt descriptive condition comparison, not a human-validated clean-fact causal effect. F labels are not verified recovery paths. Placebo changes are important controls. Do not claim U-versus-F significance from separate intervals. Repair/addition runs are not mixed into removal bars.

6. Section removals: primary figure 6 uses per-receiver loss.csv summaries; backup figure 9 shows pooled intervals. Each heatmap cell is its own paired section-versus-structured cohort. Customer statements (struct-C), tool-verified facts (struct-T), and commitments/confirmations (struct-P), each against its own matched full structured handoff. Cohorts are unequal (1,255 / 1,133 / 609). The next-step section is not removed in these conditions; related information can remain there or in the separately supplied latest customer message. These are automatic diagnostics without semantic verification of every section deletion. The three section cohorts are not matched to one another.

7. Individual cases: before → omission → after cards, Qwen3.6 receiver only, three purposive trace examples from the 39-pair audit. D0056 succeeds after the live customer restores gift intent; D0065 executes the corrected date but violates consent; D0009 already fails in the full comparator and has an unclear edited outcome. Do NOT interpret D0009 as an omission-induced failure. Full/edited trace paths and message references are retained in individual_case_data.csv. “Success” means the provisional substantive outcome, not physical fulfillment. A customer lookup is not proof of recovered intent.

Global limitations: selected success-source data, live customer continuations, one primary seed, no fully frozen historical model/decoding configuration or immutable initial DB hashes. Counts are matched runs, not independent tasks. Keep model comparisons and pooled condition comparisons distinct; all reference traces and original review decisions are unchanged.

## Files

### 01_full_history

![01_full_history](01_full_history.png)

[PNG](01_full_history.png) · [PDF](01_full_history.pdf) · [SVG](01_full_history.svg)

### 02_written_handoff

![02_written_handoff](02_written_handoff.png)

[PNG](02_written_handoff.png) · [PDF](02_written_handoff.pdf) · [SVG](02_written_handoff.svg)

### 03_cross_model

![03_cross_model](03_cross_model.png)

[PNG](03_cross_model.png) · [PDF](03_cross_model.pdf) · [SVG](03_cross_model.svg)

### 04_time_cost

![04_time_cost](04_time_cost.png)

[PNG](04_time_cost.png) · [PDF](04_time_cost.pdf) · [SVG](04_time_cost.svg)

### 05_individual_ablations

![05_individual_ablations](05_individual_ablations.png)

[PNG](05_individual_ablations.png) · [PDF](05_individual_ablations.pdf) · [SVG](05_individual_ablations.svg)

### 06_section_ablations

![06_section_ablations](06_section_ablations.png)

[PNG](06_section_ablations.png) · [PDF](06_section_ablations.pdf) · [SVG](06_section_ablations.svg)

### 07_individual_case_studies

![07_individual_case_studies](07_individual_case_studies.png)

[PNG](07_individual_case_studies.png) · [PDF](07_individual_case_studies.pdf) · [SVG](07_individual_case_studies.svg)

### 08_individual_ablation_intervals

![08_individual_ablation_intervals](08_individual_ablation_intervals.png)

[PNG](08_individual_ablation_intervals.png) · [PDF](08_individual_ablation_intervals.pdf) · [SVG](08_individual_ablation_intervals.svg)

### 09_section_ablation_intervals

![09_section_ablation_intervals](09_section_ablation_intervals.png)

[PNG](09_section_ablation_intervals.png) · [PDF](09_section_ablation_intervals.pdf) · [SVG](09_section_ablation_intervals.svg)

## Reproduction and data

figure_data.csv preserves the prior mean/CI estimates for slides 1–4. resource_distribution.csv contains every paired observation underlying the new boxplots, including undisplayed tails. ablation_transition_data.csv and ablation_transition_pairs.csv preserve every four-category count and its exact paired source runs; section_heatmap_data.csv preserves all 24 per-receiver estimates and confidence intervals. ablation_figure_data.csv preserves the backup interval-chart estimates, cohort counts and source tables. individual_case_data.csv links all three cases to their original traces and prior assessments.

Run `MPLCONFIGDIR=/tmp/agent-handoff-presentation-mpl /fs/cml-scratch/andyxu55/miniconda/envs/watermark_eval/bin/python -m handoff.presentation_figures --root .`. Tests: `python -m unittest discover -s tests -p test_presentation_figures.py`.
