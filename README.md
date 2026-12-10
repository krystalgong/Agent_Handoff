# What Must Survive an Agent Handoff?

CMSC 848N final project. When one LLM agent hands a customer conversation to another, the second agent knows only
what the handoff tells it. We measure what a handoff must contain.

Agent A serves a simulated customer in τ²-bench (airline, retail, telecom) and is stopped **before its first
database change**. Agent A's model writes a handoff. A new Agent B continues the **same conversation with the same
live simulated customer**: the database and the customer are replayed to the stop point, so only the handoff differs
between conditions. τ²-bench then scores B's result. Everything is open-weight and served with vLLM; no paid APIs.

## Pipeline

| step | module (`./run.sh <step>`) | output |
|---|---|---|
| 0. tool-calling gate per model | `probe_tools` | `data/probes/` |
| 1. Agent-A conversations (278 tasks × 4 agents = 1,112) | `generate`, `organize` | `data/full/` (not in git) |
| 2. cut points before the first write (3,225) | `cut` | `data/truncated/` |
| 3. offline verification (15 checks, no LLM) | `verify` | `data/manifest.csv`, `data/verification/` |
| 4. fact labels (customer-only U, database F) | `facts` | `data/facts/` |
| 5. handoffs written by A's own model | `write_handoffs` | `data/handoffs/` |
| 6. single-fact edits of the handoffs | `ablate_facts` | `data/ablations/` |
| 7. fixed cut samples | `sample` | `data/samples/` |
| 8. Agent B continues with the live customer | `resume` | `data/resume/` |
| 9. scoring and tables | `score`, `export`, `cross_table`, `loss_table`, `analyze` | `reports/` |
| 10. which facts each handoff kept | `fact_survival` | `data/facts/SURVIVAL.md` |
| 11. human annotation sheets and agreement | `annotate` | `data/annotation/` |

Rebuild every table after new runs: `./run.sh score && ./run.sh export && ./run.sh cross_table && ./run.sh loss_table`.

## Models

| model | role | τ²-bench success (Agent A) |
|---|---|---|
| Qwen3.5-122B-A10B | Agent A / B | 0.49 |
| Qwen3.6-27B | Agent A / B | 0.58 |
| GLM-4.7-Flash | Agent A / B | 0.51 |
| gpt-oss-20b | Agent A / B | 0.25 |
| gpt-oss-120b | customer simulator and judge (fixed) | – |

Model definitions: `configs/models.yaml`. Literature and model choice: `docs/MODELS.md`.

## Handoffs and ablations

| name | what Agent B receives |
|---|---|
| `none` | nothing about the conversation (lower bound) |
| `dialogue` | every customer and agent message, no tool calls or results |
| `transcript` | A's full history rendered as text |
| `note` | free-form summary by A's model (≤ 300 words) |
| `struct` | 4 sections: customer-stated, tool-verified, commitments, next step (≤ 300 words) |
| `full` | A's exact message history (upper bound) |
| `struct-C` / `-T` / `-P` | `struct` without the customer-stated / tool-verified / commitments section |
| `note+tools`, `struct+tools` | the summary plus A's verbatim tool results |
| `note-U`, `struct-U` | one **U** fact removed (only the customer knows it, e.g. "willing to upgrade to economy") |
| `note-F`, `struct-F` | one **F** fact removed (B can look it up again, e.g. a reservation's cabin) |
| `note-placebo`, `struct-placebo` | one sentence with no labelled fact removed (controls for editing) |
| `note+U` | a U fact the writer had dropped is added back |

In every condition B also gets the domain policy, the tools, the database at the cut and the customer's latest
message. Single-fact edits are made by gpt-oss-120b and kept only if automatic checks pass (target gone, no other
labelled fact lost, ≤ 5 words added); see `data/ablations/SUMMARY.md`.

**Customer-simulator fixes** (applied to every condition, logged per run): the *grace turn* lets B carry out a change
the customer confirmed in the same message as ending the chat ("yes ###STOP###"); the *stop check* re-asks the
customer once when it ends the chat instead of answering B's question. `passed_without_fixes` keeps the stock result.

## Experiments (seed 311, success-only cuts)

Every cut comes from a conversation in which Agent A went on to succeed (589 main-set cuts), so a failure of B points
at the handoff.

| study | writer → receiver | cuts | handoffs |
|---|---|---|---|
| Handoff type | GLM → GLM | 176 | none, dialogue, transcript, note, struct, full, struct-C/T/P, +tools |
| Writer × receiver | all 16 pairs | 318 (`data/samples/cross.csv`) | full, note, struct, struct-C/T/P |
| Single fact | all 16 pairs | 240 (`data/samples/u_candidates.csv`) | note-U/F/placebo, note+U, struct-U/F/placebo |
| Pending (needs GPU budget) | all 16 pairs | 318 | none, dialogue, transcript: `bash hpc/submit_cross_types.sh [ACCOUNT]` |

Statistics: each run is paired with its reference on the same cut, writer, receiver and seed; 95% intervals from a
bootstrap clustered by task (domain + task id). 12,074 Agent-B runs are scored.

## Results (`reports/`)

| file | content |
|---|---|
| `runs.csv` | one row per Agent-B run (columns below) |
| `summary.csv` | success rate, interval, difference to `full` and cost per agent_a × agent_b × handoff × group |
| `CROSS.md` | writer × receiver tables: success, section removal, single-fact edits, tokens |
| `LOSS.md`, `loss.csv` | which ablation causes which loss: re-asks, repeated lookups, wrong details, transfers |
| `RESULTS.md` | full analysis of one setting (`./run.sh analyze --a-model X --b-model Y --seed 311`) |

Headline numbers: no handoff costs 18 points against `full` (GLM, 43 at the pre-commit cut); `note` and `struct` are
within about 3 points of `full` and of each other, and `struct` uses about 5k fewer tokens than `note`; the receiver
model matters far more than the writer; removing tool results makes B repeat lookups (+11k tokens) without losing
success; removing one customer-only fact from a note costs about 5 points (borderline).

<details><summary><code>runs.csv</code> columns</summary>

| column | meaning |
|---|---|
| agent_a, agent_b | model that held the conversation and wrote the handoff; model that took over |
| customer_and_judge | gpt-oss-120b for every run |
| domain, scenario, task_id | τ² domain; what the customer wants; τ² task |
| cut_point, cut_id | early (~1/3), mid (~2/3) or pre_commit (last point before the first write); unique stop id |
| handoff, handoff_description, handoff_words | the condition and its length (empty for `full`) |
| removed_fact, removed_fact_class | single-fact edits only: the fact removed, U or F-db |
| seed | 311 = main results; 300-302 = pipeline tests |
| grace_turn, stop_check, stop_rechecks | simulator fixes on; times the stop check fired |
| passed, passed_without_fixes | τ² reward is 1 (database/device state and required information correct); stock τ² result |
| failure_cause | pass, no_write_made, B_transferred_to_human, customer_asked_transfer, right_action_wrong_details, wrong_or_unrequested_write, missing_some_writes, sim_stopped_after_confirm, other_check_failed, run_error_or_limit |
| b_prompt_tokens, b_completion_tokens, b_total_tokens, wall_seconds | Agent B's cost |
| b_turns, b_tool_calls, b_repeated_lookups, b_reasked_ids | B's messages, tool calls, lookups A had already made, identifiers asked again |
| customer_messages_after_cut | customer turns after the handoff |
| agent_a_original_passed | A's own outcome (1 for every success-only cut) |
| run_file | full transcript (a readable `.txt` sits next to it) |
</details>

## Repository layout

```
handoff/     pipeline code: python -m handoff.<step>, or ./run.sh <step>
configs/     models.yaml (model registry), generation.yaml (domains, user model, cut policies)
hpc/         Zaratan SLURM jobs (gen, facts, handoffs, resume, llm.sbatch) and setup
data/        manifest, cuts, facts, handoffs, ablations, samples, Agent-B runs, annotation sheets
reports/     result tables (above)
docs/        DESIGN (ablation design), RUNBOOK (commands, hypotheses, decision rules),
             DATA_FORMATS (file formats), MODELS (model choice), REMOTE_ACCESS
tests/       pytest suite, no LLM or GPU:  .venv/bin/python -m pytest -q tests
external/    tau2-bench v2.0 @ 768f3d8, unmodified, not in git
```

Each cut file (`data/truncated/<domain>/<run>/<policy>/<cut>.json`) holds `meta` (cut id, policy, scenario, source
reward, writes left), `task` (the τ² task with gold actions), `prefix_messages` (everything before the cut,
write-free) and `heldout_continuation` (what A did next; never shown to B). Readable `.txt` copies sit next to every
`.json`. Details: `docs/DATA_FORMATS.md`.

## Setup

```bash
git clone https://github.com/sierra-research/tau2-bench external/tau2-bench && git -C external/tau2-bench checkout 768f3d8
python3 -m venv .venv && .venv/bin/pip install -e external/tau2-bench pyyaml pytest audioop-lts   # audioop-lts for Python 3.13
./run.sh verify      # run.sh uses uv when available, otherwise .venv
```

## Running on Zaratan

Login needs password + Duo. Log in once (`ssh zaratan`); the SSH ControlMaster in `~/.ssh/config`
(`ControlPersist 8h`) keeps the connection for later `ssh`, `rsync` and `sbatch` calls.

```bash
# check allocation and queue (the class account cmsc848n-class is shared)
ssh zaratan 'sbalance; squeue -u $USER'
# push code (not data) to scratch, then one-time environment setup
rsync -az --exclude /data --exclude .venv --exclude 'external/tau2-bench/data/simulations' \
  ./ zaratan:/scratch/zt1/project/cmsc848n/user/$USER/handoff-v2/repo/
ssh zaratan 'bash /scratch/zt1/project/cmsc848n/user/$USER/handoff-v2/repo/hpc/setup_zaratan.sh'
# Agent-B runs: serve the receiver and gpt-oss-120b, run any step (see docs/RUNBOOK.md for all commands)
sbatch --gres=gpu:h100:2 --export=ALL,MODELS="glm-4.7-flash gpt-oss-120b",\
CMD="resume --b-model glm-4.7-flash --sample cross --conditions note struct --grace --stop-check --seed 311" hpc/llm.sbatch
# pull results back; keep the local scored.csv / results.csv
rsync -az --exclude scored.csv --exclude results.csv zaratan:/scratch/zt1/project/cmsc848n/user/$USER/handoff-v2/repo/data/resume/ data/resume/
```

Cost: a 2×H100 job bills 288 SU/h (3×H100: 432 SU/h); one Agent-B run costs about 0.5 SU. Every generation job
first runs the tool-calling gate (`probe_tools`) and stops if the model fails it. If vLLM hangs at startup, check
`logs/vllm-*.log`; `gen.sbatch` already sets `VLLM_ENABLE_V1_MULTIPROCESSING=0`, and `--enforce-eager` is the next
thing to try. `hpc/mirror_live.sh` mirrors a running generation job into `data/live/` for watching.

## Human annotation

`data/annotation/ANNOTATION_GUIDE.md`: seven labelling jobs for one annotator (full-baseline check, edit check,
fact inventory, outcome check, failure categories, and two audits). Each job folder has a `GUIDE.md`, one `sheet.csv`
to fill and a `files/` folder with the transcripts. `./run.sh annotate status` shows progress;
`./run.sh annotate score <job>` compares the labels with the automatic ones and audits τ²'s checker (jobs E, F).
