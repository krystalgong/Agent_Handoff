# Stage 2 runbook: from handoffs to findings

Written 2026-11-23. Data formats: [`STAGE2_DATA.md`](STAGE2_DATA.md). Original design: [`ABLATION_DESIGN.md`](ABLATION_DESIGN.md).
This file is the order of work, the exact commands and the decision rules. The midterm pilot (Qwen2.5-72B,
15 airline scenarios) is archived under `archive/midterm/` (git tag `midterm-v1`) and is not used.

## 0. What changed since the bundle (done locally, no GPU)

| step | command | output |
|---|---|---|
| tau2 pinned at `768f3d8` | `git clone … external/tau2-bench && git -C external/tau2-bench checkout 768f3d8` | `external/tau2-bench` |
| fact labels repaired: one consistent label per fact across early/mid/pre_commit (from the judge's own evidence turns); classes F-id / F-db / U; mechanical F check | `./run.sh facts repair && ./run.sh facts table` | `data/facts/cuts/…` (repaired fields added, originals kept), `repair_report.json` |
| fact survival, string level | `./run.sh fact_survival` | `data/facts/survival.csv`, `SURVIVAL.md` |
| 3 derived handoffs per cut: `transcript`, `struct+tools`, `note+tools` | `./run.sh write_handoffs --add-derived` | inside `data/handoffs/…` |
| fixed samples | `./run.sh sample` | `data/samples/{validity,arerun,exp2,crosswrite,u_candidates}.csv` |
| runner: `--repeats`, `--grace`, `--sample`, fact-ablation and cross-writer handoffs, per-run scores | `handoff/resume.py`, `handoff/grace.py` | |
| offline scorer (G/V, silent candidates, re-asks, redundant reads, tokens, confirm-stop) | `./run.sh score` | `data/resume/scored.csv` |
| analysis (paired, clustered bootstrap) | `./run.sh analyze` | `reports/stage2/RESULTS.md` |
| annotation sheets A–C (+ D–G once their inputs exist) | `./run.sh annotate make all` | `data/annotation/` |
| tests | `.venv/bin/python -m pytest -q tests` | 16 tests |

## 1. Definitions

- **F-id**: the customer's identifiers (user id, email, name, zip). B cannot look anything up without them, so if
  they are lost B must ask the customer again.
- **F-db**: recoverable with read tools once the customer is identified (reservation contents, membership, prices).
- **U**: exists only in what the customer said (requests, conditions, budgets, choices, preferences).
- **Silent failure** (`score.py`): B made the right operation on the right reservation/order (`G_target`), but some
  write is wrong in its details or was not requested (`V`), the customer did not object afterwards, and B's last
  message does not report a problem. Automatic flags are candidates; human job F confirms them.
- **Validated cut**: `full` with B = A succeeds in >= 2 of 3 repeats. Success contrasts are reported on validated cuts
  (and on all cuts).
- **Grace turn**: when the simulated customer answers a confirmation request with "yes ###STOP###", B may finish
  the confirmed write before the run ends. On for all runs from Phase 2 on; `reward_nograce` keeps the stock outcome.

## 2. Pre-registered hypotheses and decision rules

| | prediction | test (paired, 95% CI clustered by task) | rejected if |
|---|---|---|---|
| V0 | `full` (B = A) reproduces Agent A | `full` − A on the `validity` sample (write set) | CI not inside ±5 points |
| V1 | some written handoff matches `full` | each handoff − `full`, validated cuts | no handoff within 10 points: then add `transcript` as reference and say so |
| H1 | losing a U fact causes violations | `note-U` − `note-placebo` on V (also struct) | CI inside ±5 points (B re-asks or the customer catches it) |
| H1s | some of those are silent | same on `silent_cand` (+ job F) | no confirmed silent failure |
| H2 | losing an F-db fact costs reads, not violations | `note-F` − `note-placebo` on reads and on V | reads do not rise, or V rises as much as for U |
| H3 | real notes drop U facts more often than F | survival(U) vs survival(F-db), judge labels | U survives at least as often |

The early string-level survival numbers (section 7) already lean against H3 for facts with concrete values; the judge
run decides it. A rejected hypothesis is a result and is reported as such.

## 3. Run order (Zaratan; `hpc/llm.sbatch` serves the listed models, then runs `./run.sh $CMD`)

Sync the repo first (code + `data/`; `external/` is set up by `hpc/setup_zaratan.sh`). Every step resumes when re-submitted.

### Phase 1: LLM-only preparation (gpt-oss-120b on 1 H100, ~1 h each)
```bash
sbatch --export=ALL,MODELS=gpt-oss-120b,CMD="fact_survival --judge gpt-oss-120b" hpc/llm.sbatch
sbatch --export=ALL,MODELS=gpt-oss-120b,CMD="ablate_facts --editor gpt-oss-120b --sample u_candidates" hpc/llm.sbatch
# Exp 2 writer study: every model writes note/struct for the same 100 cuts (qwen3.6-27b's own notes are reused)
for W in glm-4.7-flash gpt-oss-20b; do
  sbatch --export=ALL,MODELS=$W,CMD="write_handoffs --writer $W --crosswrite" hpc/llm.sbatch; done
sbatch --gres=gpu:h100:2 --export=ALL,MODELS=qwen3.5-122b-a10b,CMD="write_handoffs --writer qwen3.5-122b-a10b --crosswrite" hpc/llm.sbatch
```
Then locally: `./run.sh ablate_facts --summary`, `./run.sh fact_survival --summary`, `./run.sh annotate make C D`.

### Phase 2: is the full handoff valid? (the gate for everything after it)
B = A on the `validity` sample (266 write-set cuts, A's success there = 36.1%, same as the whole write set).
```bash
for M in glm-4.7-flash qwen3.6-27b gpt-oss-20b; do
  sbatch --gres=gpu:h100:2 --export=ALL,MODELS="$M gpt-oss-120b",CMD="resume --b-model $M --a-model $M --sample validity \
    --conditions full --repeats 3 --grace" hpc/llm.sbatch
  sbatch --gres=gpu:h100:2 --export=ALL,MODELS="$M gpt-oss-120b",CMD="resume --b-model $M --a-model $M --sample validity \
    --conditions none transcript dialogue note note+tools struct struct+tools --grace" hpc/llm.sbatch
done   # qwen3.5-122b-a10b: same with --gres=gpu:h100:3
# A-vs-A: re-run Agent A from scratch on the same conversations' tasks, seeds 301 and 302 (gen.sbatch, per model/domain)
```
Locally: `./run.sh score && ./run.sh analyze` -> section 1 (V0) and 2 (V1) of `reports/stage2/RESULTS.md`;
`./run.sh annotate make E` (why `full` failed where A succeeded).
**Decision:** if V0 fails, fix the cause found in job E before Phase 3. The cheapest handoff that passes V1 becomes
the "reference handoff" for the rest of the study.

### Phase 3: Experiment 1, content and structure (B = A, main set)
```bash
for M in ...; do sbatch ... CMD="resume --b-model $M --a-model $M --set main --conditions full --repeats 3 --grace"
                 sbatch ... CMD="resume --b-model $M --a-model $M --set main --conditions none dialogue note struct \
                   struct-C struct-T struct-P transcript --grace --skip-noop"; done
```

### Phase 4: U/F fact ablations (B = A, `u_candidates`, 2 seeds)
```bash
CMD="resume --b-model $M --a-model $M --sample u_candidates --conditions note note-U note-F note-placebo note+U \
     struct struct-U struct-F struct-placebo --repeats 2 --grace"
```
Locally: `./run.sh annotate make F` (outcome check incl. every silent-failure candidate).

### Phase 5: Experiment 2, cross-model
```bash
# receivers: every B model on every writer's cuts (exp2 sample, 400 cuts)
CMD="resume --b-model $B --sample exp2 --conditions full note struct --grace"
# writers on identical prefixes: fixed receiver qwen3.6-27b, crosswrite sample
CMD="resume --b-model qwen3.6-27b --sample crosswrite --conditions note@qwen3.5-122b-a10b struct@qwen3.5-122b-a10b \
     note@qwen3.6-27b struct@qwen3.6-27b note@glm-4.7-flash struct@glm-4.7-flash note@gpt-oss-20b struct@gpt-oss-20b --grace"
```
Locally: `./run.sh annotate make G` (failure categories).

## 4. Compute (to re-estimate after Phase 2, which measures cost per run for every B model)

| phase | runs | SU at 0.4/run (GLM-4.7-Flash, measured) |
|---|---|---|
| 1 LLM-only | – | ~400 |
| 2 validity (4 models) + A re-runs | ~4.9k + 192 conversations | ~2.3k |
| 3 Exp 1 | ~5.5k | ~2.2k |
| 4 U/F ablation | ~3k | ~1.2k |
| 5 Exp 2 | ~4.4k | ~1.8k |
| **total** | ~18k | **~8k** (Qwen models cost more per run; 122B needs 3 GPUs) |

If the balance is short: Phase 2 on two models first (Qwen3.6-27B, GLM-4.7-Flash), Phase 5 receivers on 50 cuts per writer.

## 5. Human annotation (three people, every item coded by two, third adjudicates)

`./run.sh annotate status` shows progress; `./run.sh annotate score <job>` gives Cohen's kappa and `adjudicate.csv`.

| job | ready | items | per person | what |
|---|---|---|---|---|
| A fact inventory | now | 425 facts | ~283 (~4.5 h) | type, F-id/F-db/U, which gold argument the fact controls (needed for U-linked violations) |
| B revealed audit | now | 200 | ~133 (~1 h) | validates the repaired "revealed"/"tool" labels |
| C survival audit | now (string) / after Phase 1 (judge) | 240 | ~160 (~1.5 h) | validates fact survival; regenerate after the judge run |
| D ablation edit check | after Phase 1 | ~120 | ~80 (~1 h) | edits removed exactly the target |
| E full-validity failures | after Phase 2 | all | – | why `full` failed where A succeeded |
| F outcome check | after Phase 4 | flagged + 150 | ~100+ | G / V / silent / re-ask / caught, blind to condition |
| G failure categories | after Phase 3/5 | 150 | ~100 | codebook built together on the first 30 |

## 6. Reporting rules
- Report every contrast on all cuts and on validated cuts; say which one a claim uses.
- Clustered by task; never treat the 3 cuts of a conversation, or the cuts of different models on one task, as independent.
- Report `reward` (grace) and `reward_nograce` (stock tau2) for the validity table.
- Telecom: the gold writes are mostly on the customer's device, so G/V is reported for airline and retail only.

## 7. Results available before any new GPU run (2026-11-23)
See `PROGRESS.md` → "Stage 2 rebuild" and `data/facts/SURVIVAL.md`.
