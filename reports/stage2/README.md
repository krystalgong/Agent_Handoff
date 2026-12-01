# Stage-2 results: where to look

Rebuilt after every cluster job with `./run.sh score && ./run.sh export && ./run.sh cross_table && ./run.sh analyze`.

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
