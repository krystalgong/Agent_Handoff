# Stage-2 results: where to look

Rebuilt after every cluster job with `./run.sh score && ./run.sh export && ./run.sh cross_table && ./run.sh analyze`.

## Analysis audits

[Deeper execution time/cost accounting](cost_drivers/README.md): prompt/completion savings, checker-outcome strata, repeated-read composition and receiver-specific token/time reductions on one common 1,224-pair cohort. Includes a title-free four-panel slide figure.

New December 9: [direct format and timing analysis](format_timing/README.md)—1,255 matched format pairs, 196 complete conversation–receiver timing groups, and 195 groups with full-history controls. Includes title-free figures and direct format × timing interaction intervals.

Full-history baseline drop-off: [318-run diagnostic and recommended controls](full_history_diagnostic/README.md).

Title-free slide figures for full history, written handoffs, cross-model outcomes, time/cost, paired ablation transitions, section heatmaps and before/after cases (plus interval-chart backups): [presentation package](presentation/README.md). These use automatic checker comparisons and distinct matched cohorts; they do not replace the human baseline audit.

Start with the [consolidated analysis and three paper-ready figures](analysis/README.md): baseline completion/compliance, paired resource costs, and diagnostic U behavior. PDF/SVG exports, PNG previews, plot-data CSVs and a source-hash manifest are included.

The experiment tables below contain automatic diagnostics. Use the separate audits to assess their validity before interpreting success or silent-failure effects.

| Audit | Current coverage | Results |
|---|---|---|
| E: baseline/checker validity | 69 baseline decisions reviewed by Andrew; task completion and substantive/procedural compliance separated | [Checker audit](checker_audit/README.md) |
| A: extracted facts and F/U labels | 425 sampled facts, with proposed corrections and unverified recovery paths retained | [Fact audit](fact_audit/README.md) |
| D: edit validity | 120 sampled edits directly assessed; clean, retained-target, collateral-change and unclear cases separated | [Edit audit](edit_audit/README.md) |
| F: execution outcomes | 120 sampled runs have case-specific trace assessments; unresolved dimensions remain explicit and these are not new human adjudications | [Outcome audit](outcome_audit/README.md) |
| Executed-pair/resource audit | All seed-311 single edits matched to exact note/struct comparators; exported handoffs, recorded configuration and D/F coverage checked | [Paired audit](paired_audit/README.md) |
| Targeted paired outcomes | Eight exact pairs inspected; comparator failures, retained choices, live-customer repairs and inactive targets separated | [Paired outcome cohort](paired_outcomes/README.md) |
| U input and diagnostic expansion | All 25 proposed-clean U groups screened across receivers; ten diagnostic Qwen3.6 pairs assessed with baseline, target and overall outcomes separated | [Expanded U analysis](paired_outcomes/u_diagnostic_results.md) |
| U receiver expansion | All 39 diagnostic U pairs across four receivers / eight task clusters assessed; live repair, original-target mismatch and comparator eligibility separated | [All-receiver U analysis](paired_outcomes/u_multireceiver_results.md) |

F was sampled partly using automatic silent-failure flags. Its counts are descriptive, not population rates. Successful full-context E runs do not automatically validate the corresponding unablated note/struct handoffs. The paired audit retains edit-validity/outcome uncertainty and supplies task-clustered resource contrasts; it does not turn checker passes into validated success effects.

The targeted outcome cohort is provisional and purposively selected. It also finds that D0067 removes preference wording while retaining the explicit chosen-variant ID; keep this operational limitation alongside its original D candidate label. A candidate edit is not proof that the omitted information has lost all influence on the intended action.

The expanded U screen finds six edit groups where the omitted intent is still in the separately supplied latest customer message. These cover 24 matched executions in the reviewed D subset, not a population estimate over all U runs. The diagnostic outcome expansion keeps failed comparators and live-request changes visible; an overall policy failure is not automatically an executed violation of the omitted constraint.

| file | one row per | use |
|---|---|---|
| `runs.csv` | Agent-B run | every result, filter by any column |
| `summary.csv` | agent_a x agent_b x handoff x seed x group | pass rates, intervals, difference to `full`, cost |
| `CROSS.md` | – | writer x receiver tables (success, section-removal effects, tokens) |
| `RESULTS.md` | – | all analyses for one setting (`./run.sh analyze --a-model X --b-model Y --seed 311`) |
| `LOSS.md`, `loss.csv` | ablation x metric | which ablation causes which information loss (re-asks, lookups, wrong details, silent failures) |

## What we ran (all seed 311, success-only cuts: Agent A succeeded on the original conversation)

Agent A serves a simulated customer (gpt-oss-120b) in tau2-bench and is stopped before its first database write.
Agent B gets a handoff and finishes with the same live customer. Models: Qwen3.5-122B, Qwen3.6-27B, GLM-4.7-Flash,
gpt-oss-20b (open-weight, vLLM on Zaratan). Customer-only facts are **U** (wishes, conditions, budgets); facts B can
look up again are **F** (F-id = identifies the customer, F-db = in the database).

| study | writer (A) x receiver (B) | cuts | handoffs | result file |
|---|---|---|---|---|
| 1. Handoff types | GLM -> GLM | 176 | none, full, transcript, dialogue, note, struct | `RESULTS.md`, `summary.csv` |
| 2. Section removal | GLM -> GLM | 176 | struct-C / -T / -P, struct+tools, note+tools | `RESULTS.md` |
| 3. Cross-model + section removal | 4 x 4 | 318 (100 per writer, gpt-oss-20b 18) | full, note, struct, struct-C / -T / -P | `CROSS.md` sec. 1-4 |
| 4. Single-fact ablation | 4 x 4 | 240 cuts with a U fact | note-U / -F / -placebo / +U, struct-U / -F / -placebo (+ unedited note, struct) | `CROSS.md` sec. 5, `LOSS.md` |
| 5. Information loss | all of 2-4 | – | each ablation paired with its base | `LOSS.md`, `loss.csv` |
| (pending budget) | 4 x 4 | 318 | none, dialogue, transcript | `hpc/submit_cross_types.sh` |

Single-fact edits are made by an LLM editor (gpt-oss-120b) on the real note/struct that Agent A wrote, and kept only
if automatic checks pass (target gone, no other labelled fact lost, <= 5 words added); counts and rejection reasons
in `data/ablations/SUMMARY.md`. Placebo = remove a sentence/item carrying no labelled fact (controls for "the text
was edited"). Which facts real summarizers drop: `data/facts/SURVIVAL.md`. Human checks: `data/annotation/README.md`.

**Main results use seed 311** (grace turn + stop check on, success-only cuts). Seeds 300-302 are pipeline tests.

## runs.csv columns

| column | meaning |
|---|---|
| agent_a | model that held the original conversation and wrote its handoff (note/struct) |
| agent_b | model that took over after the cut |
| customer_and_judge | simulated customer and evaluation judge (gpt-oss-120b for every run) |
| domain, scenario, task_id | tau2 domain; what the customer wants (gold write types); tau2 task |
| cut_point | where A was stopped: early (~1/3), mid (~2/3), pre_commit (last point before the first write) |
| cut_id | unique id of the stop point |
| handoff, handoff_description | what B was given (see table below) |
| handoff_words | length of the handoff text (empty for `full`: B gets A's native messages) |
| removed_fact, removed_fact_class | single-fact ablations only: the fact removed and its class (U = customer-only, F-db = in the database) |
| seed | run seed (311 = main results) |
| grace_turn, stop_check | simulator fixes on (customer's "yes ###STOP###" treated as yes; one re-ask after a bare stop) |
| passed | 1 if tau2's reward is 1 (final database / device state correct and required information communicated) |
| passed_without_fixes | the stock tau2 outcome without the grace turn |
| failure_cause | automatic label (pass, no_write_made, B_transferred_to_human, customer_asked_transfer, right_action_wrong_details, wrong_or_unrequested_write, missing_some_writes, sim_stopped_after_confirm, other_check_failed, run_error_or_limit) |
| b_prompt_tokens, b_completion_tokens, b_total_tokens | tokens Agent B's model read / wrote, summed over its calls |
| wall_seconds | run time (noisy: 32 runs share the GPU servers) |
| b_turns, b_tool_calls, b_repeated_lookups | B's messages; B's tool calls; lookups A had already made |
| b_reasked_ids | identifiers (user id, order id, ...) B asked for again although the customer had given them |
| customer_messages_after_cut | customer turns after the handoff |
| stop_rechecks | times the stop check re-asked the customer |
| agent_a_original_passed | A's own outcome from this conversation (1 for all success-only cuts) |
| run_file | full transcript of the run (`.txt` next to it is readable) |

## Handoff conditions

| handoff | B gets |
|---|---|
| none | nothing (lower bound) |
| full | A's exact message history (upper bound) |
| transcript | A's history rendered as text |
| dialogue | customer/agent text only, no tool calls or results |
| note | A's free-form summary (<= 300 words) |
| struct | A's 4-section summary: customer-stated / tool-verified / commitments / next step |
| struct-C / struct-T / struct-P | struct minus the customer-stated / tool-verified / commitments section |
| struct+tools, note+tools | struct / note plus A's verbatim tool results |
| note-U / note-F / note-placebo / note+U (and struct-U/-F/-placebo) | single-fact edits (see docs/STAGE2_PLAN.md) |

## summary.csv columns

`group` is `all`, `domain=<d>` or `cut_point=<p>`. `pass_rate_pct` with `ci95_low_pct`-`ci95_high_pct` (bootstrap over
tasks). `diff_vs_full_pts` = mean paired difference to `full` on the same cuts, with its interval. Cost columns:
`median_b_total_tokens`, `mean_extra_tokens_vs_full`, `median_wall_seconds`, `median_b_tool_calls`.
