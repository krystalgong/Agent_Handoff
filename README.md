# What Must Survive an Agent Handoff?

CMSC 848N final project. Agent A serves a simulated customer in τ²-bench and is stopped midway, **before
any database-changing tool call**. Agent B continues from a handoff written by A and must finish the job.
We ablate the handoff's **structure** and **content**, and we vary the models used for A and B.
**Open-weight models only.** No paid APIs are used: the agents, the user simulator and tau2's evaluation judges
are all served by vLLM (see `handoff/tau2_launch.py`).

**Status (2026-11-23): Stage 1 (data) done; Stage 2 (handoff runs) code complete and tested locally, GPU runs next.**
Start with [`docs/STAGE2_PLAN.md`](docs/STAGE2_PLAN.md) (run order, commands, hypotheses, annotation) and
[`docs/STAGE2_DATA.md`](docs/STAGE2_DATA.md) (file formats). [`PROGRESS.md`](PROGRESS.md) is the work log.
The midterm pilot (Qwen2.5-72B, 15 airline scenarios) is archived in `archive/midterm/` (git tag `midterm-v1`).

## Repository layout
```
handoff/        all pipeline code (python -m handoff.<step>, via ./run.sh <step>)
configs/        models.yaml (model registry), generation.yaml (domains, user model, cut policies)
hpc/            Zaratan SLURM jobs: gen / facts / handoffs / resume, and llm.sbatch (serve models + run any step)
docs/           STAGE2_PLAN (runbook), STAGE2_DATA (formats), ABLATION_DESIGN, MODELS, REMOTE_ACCESS
data/           manifest.csv, truncated/ (cuts), facts/ (labels), handoffs/ (handoff conditions), samples/,
                ablations/ + crosswrite/ (Phase 1 outputs), resume/ (Agent B runs), annotation/ (human sheets)
reports/stage2/ RESULTS.md from ./run.sh analyze
tests/          pytest suite (no LLM, no GPU)
external/       tau2-bench v2.0 @ 768f3d8, unmodified (not in git; see dist/TAU2_VERSION.txt)
archive/midterm midterm code, data and docs (read-only)
dist/           packaged bundles
```
Local setup without uv: `python3 -m venv .venv && .venv/bin/pip install -e external/tau2-bench pyyaml pytest audioop-lts`
(`audioop-lts` is needed on Python 3.13). `./run.sh` uses uv when present, else `.venv`.

## Stage 2 pipeline
```
  facts repair      ──► consistent fact labels + F-id / F-db / U classes
  write_handoffs    ──► data/handoffs/  none full dialogue note struct struct-C/T/P + transcript struct+tools note+tools
  ablate_facts      ──► data/ablations/  note/struct minus one U fact, one F fact, a placebo; note + a dropped U fact
  sample            ──► data/samples/    validity, arerun, exp2, crosswrite, u_candidates
  resume            ──► data/resume/     Agent B runs (tau2, open judge), --repeats, --grace
  score / analyze   ──► data/resume/scored.csv, reports/stage2/RESULTS.md
  fact_survival     ──► data/facts/survival.csv  which facts each handoff kept
  annotate          ──► data/annotation/ sheets for three annotators, kappa, adjudication
```

## Stage 1 pipeline
```
  generate ──► data/raw/<domain>/<agent>__user-<user>.json            (stock tau2 output)
  organize ──► data/full/<domain>/<run>/<task>__trial<k>.{json,txt}      FULL conversations
  cut      ──► data/truncated/<domain>/<run>/<policy>/…{json,txt}        STOPPED-MIDWAY prefixes
  verify   ──► data/verification/SUMMARY.md, data/manifest.csv
```
Run any step with `./run.sh <step> …`, which uses tau2's uv environment:
```bash
./run.sh probe_tools --model qwen3.6-27b      # tool-calling gate (structured calls, right tool, valid args)
./run.sh generate --domain airline --agent qwen3.6-27b   # user sim + judges = gpt-oss-120b; or --all
./run.sh organize           # all of data/raw
./run.sh cut                # all of data/full
./run.sh verify             # everything; writes the manifest
```
Large runs go on Zaratan: see [`hpc/README.md`](hpc/README.md).

## Data contract (what downstream Agent-B code consumes)
Each truncated file contains:
- `meta`: cut id, source conversation, policy (`early | mid | pre_commit`), cut index, scenario label,
  source reward, the original next agent turn, and the writes still left for B.
- `task`: the full tau2 task (user scenario, gold actions, evaluation criteria).
- `prefix_messages`: exactly what happened before the cut (tau2 message dicts, write-free).
- `heldout_continuation`: what Agent A actually did next. For analysis only; never shown to B.

To resume with Agent B, set `task.initial_state.message_history = prefix_messages`. tau2's orchestrator
replays the prefix into the environment and gives the user simulator the true history. A custom agent
class decides what B sees (the handoff instead of the raw prefix).

## Domains and situations
| Domain | Tasks | Situation labels |
|---|---|---|
| airline | 50 | cancel, change_flight, baggage, passengers, book, compensate, combinations, no_write (refusal/info) |
| retail | 114 | cancel, modify_items, order_address, payment, return, exchange, user_address, combinations, no_write |
| telecom | 114 base (2285 full) | issue type (mobile_data / mms / service) × number of faults × persona (None/Easy/Hard) |
| mock | 10 | pipeline smoke tests only |

## Models
See [`docs/MODELS.md`](docs/MODELS.md) for the literature review, the S/M/W model tiers, the A→B pairing
matrix and the user-simulator choice. Model definitions live in `configs/models.yaml`.

## Verification
`handoff/verify.py` runs 15 offline checks (including agent tool-calling health: unknown tools, tool calls leaked as text, env errors, loops):
- 7 on full conversations: schema, termination, deterministic replay, DB-reward recompute, tool errors,
  user-simulator sanity, commit.
- 6 on prefixes: exact prefix, write-free, valid boundary, replay, resumable, work left.

A cut is in the **primary** set only if its source conversation got reward 1 and every check passed.

## Layout
`external/tau2-bench` is upstream τ²-bench v2.0 (commit `768f3d8`), unmodified. All our code lives in
`handoff/`, `configs/`, `hpc/` and `docs/`. [`PROGRESS.md`](PROGRESS.md) is the live work log.
