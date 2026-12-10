# Stage-2 analysis and visualization checklist

Owner: Andrew Xu, with team input for annotation, experiment design and new runs.
Created December 1, 2026. This is a work plan, not a new analysis or certification of the reported findings.

Start with [the results guide](../reports/stage2/README.md), [Stage-2 runbook](STAGE2_PLAN.md), and [annotation instructions](../data/annotation/README.md). Reuse `handoff/analyze.py`, `cross_table.py`, `loss_table.py`, `export.py` and the existing annotation workflow.

## Completed analysis package — December 7, 2026

- [x] Consolidate the E/A/D/F audits, all matched resource pairs and 39 diagnostic U pairs into [one evidence-backed report](../reports/stage2/analysis/README.md), with separate sample denominators and evidence levels.
- [x] Export baseline completion/compliance, paired resource contrasts and U behavior figures as PDF, SVG and PNG, each with plot-data CSVs and explicit captions.
- [x] Preserve unknowns, metric-specific missingness, task-clustered resource intervals and provisional paired judgments; record source/code/output hashes and reproduction instructions.

This completes the current figure/report package, not every research question below. Causal U-versus-placebo success effects, recovery-path replay, remaining ambiguous comparators, broader design/repeat validation and citation verification remain outstanding. The older unchecked work-plan items describe those broader scopes and should not be read as negating the completed package.


- [x] December 9 follow-up: [direct structured/free-form and format × timing contrasts](../reports/stage2/format_timing/README.md), including same-conversation cohorts, receiver breakdowns and full-history timing controls. These are checker/resource analyses; they do not identify natural information survival by stage or a causal timing effect.

## Scope and immediate observations

- The current Stage-2 design lets B continue with the **live customer**. Asking is a recovery mechanism with interaction cost; it is not the archived midterm's unavailable-customer blocker.
- Main runs use seed 311; seeds 300–302 are pipeline tests unless explicitly used for a separately identified validity/repeat study.
- The inspected `runs.csv` contains 12,074 rows, including 11,981 seed-311 rows. These are an inventory snapshot, not independent experimental units or a common complete cohort. `RESULTS.md` and `CROSS.md` cover different subsets.
- `analyze.py::validated_cuts` accepts a single successful full run, despite the report heading describing a >=2/3 repeat criterion. Distinguish single-run screening from repeat validation.
- The success-only source set makes A's success 100% by construction. A–B differences on this set cannot alone validate the handoff pipeline or identify a causal handoff penalty.
- Reported note-U changes relative to note are insufficient to establish a U-specific effect: placebo edits also change wrong-detail and silent-candidate rates. Compute direct paired U-versus-placebo contrasts.
- Different writers generally generated different conversations/cuts. A cross-model matrix alone does not isolate writer quality. Use the shared-prefix `crosswrite` experiment for that question.
- Human annotation folders exist, but their presence does not demonstrate completed or adjudicated labels. Automatic silent and removed-fact-link flags remain candidates.

## P0 — Establish trustworthy analysis inputs

- [ ] Freeze a dated input snapshot: CSV/raw-score hashes, source commit, filters, report-generation settings and completion timestamp. Keep generated analysis artifacts separate from experiment data.
- [ ] Inventory actual completed runs by sample, writer, receiver, domain, task, cut position, condition and seed/repeat; reconcile CSV/report count differences before plotting.
- [ ] Build a coverage/missingness table: expected, built, run, failed, missing, skipped-no-op and pairable. Keep unavailable cells distinct from zero success.
- [ ] Audit pair identities and uniqueness, including sample, source conversation/cut, actual handoff writer, receiver, repeat seed and execution settings. Detect duplicate overwrites and unmatched controls.
- [ ] Verify controls are comparable: same initial environment/customer history, latest-message visibility, receiver/model settings, budgets, grace/stop-check settings and intended handoff change. Distinguish section deletion, fact editing and format rewriting.
- [ ] Verify full-history continuation on the independent `validity` sample and compare A–A rerun variability where available. Audit full failures through annotation job E; report grace and stock outcomes separately.
- [ ] Correct the repeat-validation labels and denominators. Show all eligible cuts as primary results and full-success-conditioned subsets as explicitly selection-conditioned sensitivity results. Do not imply repeated validation without repeats.
- [ ] Audit metric definitions against code: reward versus operation-target hits versus exact arguments/state; attempted versus successful writes; rates versus counts; missing/unsupported values versus zero. Verify telecom G/V handling before pooling domains.
- [ ] Coordinate human review: prioritize E (baseline), D (edit validity), A (fact class/gold argument), and F (outcomes/silent candidates), with G for failure categories. Check actual completed sheets, report agreement and adjudication, and keep automatic versus confirmed labels distinct.

**Deliverable:** versioned analysis manifest, data-coverage table, metric dictionary and an exclusion/limitations log. No new GPU runs are needed for this audit.

## P1 — Answer the main research questions

### 1. Which handoff formats preserve performance?

- [ ] Compare `none`, `full`, `transcript`, `dialogue`, `note` and `struct` within matched cuts and receiver settings; include tool-appended variants where comparable runs exist.
- [ ] Report paired success differences, absolute success, task/cut/run denominators and task-clustered intervals. Use the same matched subset when presenting control levels and differences.
- [ ] Test practical equivalence/noninferiority only with a justified, frozen margin and suitable inference procedure. An interval crossing zero does not establish equivalence; failure to demonstrate equivalence does not establish a meaningful difference.
- [ ] Separate the descriptive note-versus-struct package comparison from a pure formatting claim: A can write different content in the two formats. Use controlled/shared-content evidence before attributing effects to structure alone.

### 2. What is the effect of losing customer-only versus recoverable information?

- [ ] Compute direct `note-U − note-placebo` and `struct-U − struct-placebo` contrasts on the same eligible cuts, writers, receivers and seeds.
- [ ] Compute corresponding F-versus-placebo contrasts. Verify whether removed F items are F-id or F-db; analyze them separately because recovering an identifier can require the customer.
- [ ] Compare U and F effects on their common support; report class/target/domain imbalances and pair counts. Do not subtract pooled percentages from different cohorts and call that the U–F contrast.
- [ ] Analyze `note+U − note` as a repair intervention, conditional on an originally omitted U fact. Treat its population separately from removal experiments.
- [ ] Audit automatic edit acceptance and rejection: target actually absent, no collateral fact loss, no new instructions, no leakage through the latest message/other sections, and removal length/type. Report selection introduced by edit acceptance and placebo availability.
- [ ] Check whether placebo edits change outcomes or behavior on their own. Do not treat nonzero placebo effects as harmless noise without inspecting examples.

### 3. Which structured sections matter?

- [ ] Compare `struct-C/T/P` with the same original `struct`, restricting each contrast to nonempty edited sections; report no-op exclusions and original section sizes.
- [ ] Evaluate success, re-asking, redundant reads, constraint-detail errors and token costs together. Do not rank section importance from unmatched raw pass rates or unequal eligible populations.

**Deliverable:** one primary contrast table covering format, U/F/placebo, repair and section-removal results, with explicit populations and units.

## P1 — Explain the mechanisms, not just the pass rates

- [ ] Audit recovery metrics: questions, re-asked identifiers, repeated tool calls and post-cut customer turns. Check whether the requested/returned information is actually the omitted target, whether the lookup succeeded, and whether B used it correctly.
- [ ] Validate wrong-detail and unrequested-write flags against the final request and policy. A mismatch with a gold action list is not automatically an unauthorized operation; a tool success is not automatically correct execution.
- [ ] Replace keyword-only removed-fact links with human `gold_arg` mappings where available; retain provenance and unsupported/unknown labels. Report human-linked and automatically linked results separately.
- [ ] Audit silent candidates using actual operation/state evidence, the active constraint, the customer's subsequent objection or lack of objection, and B's completion/disclosure. Distinguish silent violations, customer-caught violations, benign deviations and evaluator errors.
- [ ] Examine base-pass→edit-fail flips **and** base-fail→edit-pass rescues, including placebo flips. Use all matched cases for the main effect and the conditional subsets only to explain trajectories.
- [ ] Build 4–6 trace-supported examples: U recovered by asking; F-db recovered through tools; a human-confirmed silent violation if one exists; customer interception; placebo/unclear mechanism; and low-impact omission. Include a counterexample to the thesis when supported.
- [ ] For each case, show removed text, retained alternatives, baseline versus edited actions/results, final outcome, customer interaction and token accounting. State what is observed and what causal attribution remains uncertain.

**Deliverable:** adjudicated failure/recovery codebook, automatic-versus-human agreement table and an evidence-linked case-study gallery.

## P2 — Model, position, domain and survival analyses

- [ ] Reproduce writer×receiver success/difference tables with per-cell denominators, independent task counts, intervals and missingness. Keep the 18-cut gpt-oss writer cohort visibly distinct from 100-cut cohorts.
- [ ] Isolate receiver sensitivity by comparing receivers on identical source cuts and handoffs. Isolate writer effects on the common-prefix `crosswrite` sample; otherwise describe differences as writer-plus-source-population differences.
- [ ] Analyze early/mid/pre-commit interactions within tasks/conversations; avoid treating three cuts as independent tasks or comparing different position cohorts without reporting their composition.
- [ ] Stratify by domain and task/scenario category. Account for telecom's device-state outcomes and unavailable G/V definitions; show airline/retail constraint analyses separately where necessary.
- [ ] Compare fact survival by F-id/F-db/U and semantic type for note/struct and writer. Label concrete-value string matching separately from semantic judge/human survival; audit negation, scope and conditional preferences.
- [ ] Explore whether survival predicts downstream outcomes after accounting for task, domain, cut and model. Treat regression as associative, use appropriate task clustering and check sparse cells/separation. Freeze confirmatory contrasts, distinguish exploratory interactions and address multiple comparisons.

**Deliverable:** model/position/domain appendix and a clearly labeled exploratory survival–outcome analysis. Report findings against the hypotheses as well as supporting ones.

## P2 — Resource and efficiency accounting

- [ ] Reconcile prompt, completion and total execution tokens; distinguish handoff **words**, tokenizer-based handoff tokens and full-history context size. Do not plot `full`'s empty handoff-word field as zero input information.
- [ ] Compute paired changes in total tokens, reads, all tools, turns and customer messages; distinguish input reduction from repeated-context/recovery overhead. Preserve missing measurements and separate runtime errors/early termination.
- [ ] Report costs on all matched attempts and alongside outcomes. Avoid a success-only token comparison that hides early failures; if using tokens-per-success, define the numerator/denominator and include failed-attempt cost.
- [ ] Treat wall time as secondary because concurrent server load is noisy. Do not infer money or GPU usage from token counts without actual accounting data. Identify useful quality/cost tradeoffs only within comparable populations and endpoints.

**Deliverable:** resource table with quality outcomes and denominators, plus one audited token-decomposition example.

## P2 — Figure production queue

Every final figure needs a precise question, population/filter, reference condition, unit, independent task count, uncertainty method and a caption explaining limitations. Export publication-ready PDF/SVG and PNG previews with the underlying plot-data CSV.

| Priority | Figure | What it should communicate | Starting inputs |
|---|---|---|---|
| 1 | Coverage matrix / study-flow panel | What exists, what is missing, and how cuts enter each contrast | `runs.csv`, sample manifests, ablation summary |
| 1 | Primary paired-effects forest plot | U/F versus placebo; repair and section effects, with intervals and n | validated common-support contrasts from scoring/analysis |
| 1 | Recovery-versus-loss small multiples | Asking, target recovery, wrong details and confirmed/candidate silence as separate endpoints | `loss.csv`, scored rows, adjudication |
| 1 | Quality–cost plot | Success versus execution tokens for matched format conditions; display uncertainty | matched run-level metrics / `summary.csv` |
| 2 | Writer×receiver heatmaps | Full/note/struct outcomes and paired differences; annotate n and missing cells | `CROSS.md` underlying paired data |
| 2 | Fact-survival grouped plot | F-id/F-db/U and preference/constraint survival by format; distinguish label provenance | survival CSV plus human audit |
| Appendix | Cut-position/domain plots | Where effects vary; display repeated-task dependence | matched runs and sample manifests |
| Appendix | Transition / case timeline panels | Pass→fail and fail→pass, and concrete recovery/violation sequences | scored pairs and selected transcripts |

- [ ] Implement reusable plotting scripts over saved plot-data tables, using standard scientific plotting libraries and the existing analysis helpers rather than manually copying Markdown values.
- [ ] Establish consistent model/condition ordering, accessible colors, axis scales, percentage-point versus count units and zero-centered contrast axes. Annotate small cells; avoid legends or pooled averages that hide sample imbalance.
- [ ] Check figures against exact tables and source traces, inspect rendered PDFs for clipping/legibility, and write captions that label automatic candidates and pending human decisions.

## P3 — Paper, presentation and reproducible handoff

- [ ] Maintain a claim–evidence register: question/hypothesis, precise contrast, cohort, estimate/interval, task count, label provenance, caveat, table/figure and supporting traces.
- [ ] Reconcile report scope and freshness. For example, GLM-only `RESULTS.md` saying a fact test is not run must not be interpreted as absence of that test from cross-model results. Freeze one report snapshot for submission.
- [ ] Write the final Results and Limitations around the strongest supported findings and falsifications. Do not reuse the archived 15-scenario midterm conclusions or unavailable-customer assumptions as Stage-2 evidence.
- [ ] Prepare a compact presentation: design/coverage, main contrasts, cost/recovery findings, audited cases and remaining limitations. Confirm the actual final submission date and page/slide limits with the team.
- [ ] Package analysis code, tests, exact commands, environment versions, seeds/bootstrap settings, plot CSVs, figures and read-only source hashes. Test one-command CPU-only regeneration in a clean output directory.

## First work session: concrete order

1. Freeze the seed-311 coverage inventory and identify the exact validity/repeat evidence.
2. Audit scoring definitions and edit validity with the team; distinguish unsupported flags from genuine errors.
3. Produce the common-support U/F-versus-placebo contrast table and its first forest plot.
4. Audit representative recovery/silent/placebo trajectories and link them to the quantitative results.
5. Add matched quality–cost and cross-model figures, then build the claim–evidence register and paper/presentation assets.

This role owns analysis and visualization. Request missing repeats or shared-prefix experiments from the execution owner only when they are needed for a specific claim; do not expand GPU scope before identifying the analytical gap.
