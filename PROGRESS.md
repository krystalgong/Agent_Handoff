# What Must Survive an Agent Handoff? — live progress

_Updated by Claude as work happens. Open with Markdown preview (Cmd+Shift+V)._

## Status board  (last update 18:10)

| # | Step | Status |
|---|------|--------|
| 1 | Environment check (RTX 5080 16GB, uv, ollama, Tailscale, VS Code tunnel) | ✅ |
| 2 | tau2-bench v2.0 (`768f3d8`) in `external/tau2-bench/`, env installed | ✅ |
| 3 | Literature review → [`docs/MODELS.md`](docs/MODELS.md) | ✅ |
| 4 | **Open weights only** (your decision): API models removed; agents S/M/W = Qwen3.5-122B / Qwen3.6-27B / gpt-oss-20b; user-sim + judges = gpt-oss-120b; tau2's paid judges redirected by `handoff/tau2_launch.py` | ✅ |
| 5 | Pipeline `handoff/`: probe_tools → generate → organize → cut → verify | ✅ |
| 6 | Local end-to-end test: airline × 3 tasks (qwen3:14b) → 3 full + 9 cuts, all checks pass | ✅ `data/` |
| 7 | **Tool-calling safeguards for small models** (your request) | ✅ |
|   | · `probe_tools.py`: single, chained and restraint probes on the real tools; the gate blocks generation if accuracy < 0.8 or any call leaks as text | gemma4:12b **failed** (chained 0/5); gpt-oss:20b and qwen3:14b passed |
|   | · `verify.py` F8/T7: unknown tools, calls leaked as text, env errors, loops, empty turns, reported per run | ✅ |
| 7b | Open-model judges confirmed working without any API key: a retail NL assertion was judged by gpt-oss:20b (met, with justification) | ✅ |
| 7c | Checks caught real small-model failures in the local runs (below) → those cuts excluded from `primary` | ✅ |
| 8 | Zaratan scripts `hpc/` (2–3 H100s per job: agent + user-sim, probe gate built in) | ✅ drafted, needs your Duo login to test |
| 9 | Remote access from the Mac: VS Code tunnel `dreadnought` (service, linger on) | ✅ |

## 👀 Watch generation live
Open in VS Code (Markdown preview, Cmd+Shift+V): **`data/live/<domain>/<agent>__user-<user>/LIVE_STATUS.md`**.
It is refreshed every ~20 s and mirrored from Zaratan by `hpc/mirror_live.sh`, which runs in the background.
- `running/*.txt`: each conversation **still in progress**, turn by turn (agent / user / tool calls / tool results)
- `done/*.txt`: each finished conversation, with reward and termination reason
- `data/live/_joblogs/*.out`: raw SLURM job logs
- After the job: `data/full/.../*.txt` (full conversations) and `data/truncated/.../<policy>/*.txt`
  (the same conversation with a `HANDOFF CUT` line at the stop point) are written next to every `.json`.

## Zaratan status
- Logged in (SSH master socket open for 8 h). Code is at `/scratch/zt1/project/cmsc848n/user/rtomal/handoff-v2/repo`.
- Allocation: only **`cmsc848n-class`** is visible (Franz Klein's project is not a SLURM account for you).
  It is **shared by the class**: 100 kSU limit, **22.6 kSU left**, you have used 0.9 kSU.
- Billing per GPU-hour: H100 144 SU, A100 48 SU. A 2×H100 job (8 CPU, 96 GB) costs about **440 SU/h**.
  The A100 partition was full (0 idle); 5 H100 nodes were idle.
- H100 nodes run driver 595.71 / CUDA 13.2; node-local NVMe is at `/tmp` (12 TB).
- ✅ setup done: vLLM 0.21.0 and tau2 envs installed; Qwen3.6-27B, gpt-oss-120b and gpt-oss-20b weights downloaded.
- ❌ smoke #1 (job 24188863, ~33 min ≈ 240 SU) never got vLLM up. Imports from BeeGFS took ~15 min, then a JIT kernel compile hit the 30-min wait.
  Fixes: the env is unpacked to node NVMe from a tarball (now 14 s), `--gdn-prefill-backend triton`, `--language-model-only`, 45-min wait.
- ❌ smoke #2 (job 24193312, ~5 min): vLLM is now fast (compile done in ~5 min), but FlashInfer's sampler tried to JIT-build with `ninja` → fixed with `VLLM_USE_FLASHINFER_SAMPLER=0`.
- ❌ smoke #3 (24193482): Qwen hybrid-attention cache limit → `--max-num-seqs 64`
- ❌ smoke #4 (24193650): gpt-oss-120b out of KV memory → 0.95 util, 32k ctx, smaller prefill batches
- ❌ smoke #5 (24193818): gpt-oss tokenizer vocab download (compute nodes are offline) → pre-downloaded tiktoken + offline env vars
- ❌ smoke #6 (24194044): my rsync `--exclude data` also skipped tau2's own `external/tau2-bench/data/` → now `--exclude /data`
- ✅ **smoke #7 (24194227) PASSED**: Qwen3.6-27B probe 18/18; 5/5 airline conversations pass all checks (mean reward 0.8); 13 cuts, 11 primary; 0 tool-health issues. 22 min, ~105 SU (billing counts GPUs only: 288 SU/h for 2×H100). Avg conversation 2.5 min (43–303 s). Smoke outputs archived in `data/_smoke/`.
- ▶️ **Full generation, 1 trial (your decision)**: airline jobs 24195717 (Qwen3.6-27B), 24195718 (GLM-4.7-Flash), 24195719 (gpt-oss-20b) submitted; Qwen3.5-122B weights downloading. Retail and telecom follow once airline checks out.
- ➕ **GLM-4.7-Flash added as a 4th agent** (third model family; `glm47` tool parser and `glm45` reasoning parser verified in vLLM 0.21; weights downloading)
- Next: a 5-task airline smoke job (~0.5 h ≈ 200 SU), then **a budget decision from you** before the full runs.

## Folder layout
```
configs/models.yaml        model registry (API / vLLM / ollama)
configs/generation.yaml    domains, trials, user model, cut policies
handoff/generate.py        Stage A: full Agent-A conversations via the tau2 CLI → data/raw/
handoff/organize.py        one file per conversation + scenario labels → data/full/<domain>/<agent>__user-<u>/
handoff/cut.py             midway prefixes (no agent writes) → data/truncated/<domain>/<run>/<early|mid|pre_commit>/
handoff/probe_tools.py     tool-calling gate per model → data/probes/<model>.json
handoff/tau2_launch.py     runs tau2 with its judges redirected to our open model
handoff/verify.py          15 offline checks (incl. tool health) → data/verification/SUMMARY.md, data/manifest.csv
hpc/                       Zaratan setup + SLURM job
docs/MODELS.md             literature review + model roster
```

## Key design decisions
- **Cuts** (at agent-turn boundaries in the write-free region before the agent's first WRITE or transfer):
  `early` ≈ 1/3, `mid` ≈ 2/3, `pre_commit` = the last boundary before the first consequential write.
- Agent B resumes through tau2's own `initial_state.message_history`. The user simulator keeps the true history;
  Agent B sees only the handoff.
- **Primary eval set** = cuts whose source conversation earned reward 1 and passed every check (`manifest.csv: primary`).
- Situations: airline/retail are labelled by gold write type (cancel, change_flight, exchange, return, …,
  or no_write = refusal/info); telecom by issue type × number of faults × persona.

## Log
- 16:40 cloned tau2-bench, installed env
- 16:43 mock smoke test passed
- 16:45 literature review done → docs/MODELS.md
- 16:48 pipeline written; local end-to-end test started
- 16:55 Zaratan scripts drafted
- 17:05 README, hpc/README.md, docs/REMOTE_ACCESS.md written; mock data passes the pipeline → see `data/`
- 17:11 airline end-to-end run finished (~23 min for 3 tasks locally). Task 2 got reward 0: the agent issued a $50
  `send_certificate` that the gold solution does not have. Correctly left out of the primary set.
- 17:15 verify.py: the summary now groups by domain/run (it used to merge mock and airline runs that share a name).
- Caveat: airline tasks 0–2 are all `no_write` (refusal/info). Write scenarios (cancel, change_flight, …) still need
  checking on a larger run.
- 17:10 local airline test done (3 conversations, 9 cuts); fixed a relative-path bug in cut/organize
- 17:20 switched to open weights only; judges redirected (airline uses COMMUNICATE, retail uses NL_ASSERTION judges)
- 17:35 tool-calling probe + tool-health checks added; gemma4:12b fails the chained probes
- 17:50 failures caught on local test data:
  * gpt-oss:20b agent (airline) called `transfer_to_human_agents` repeatedly until max_steps → F2 fail + F8 loop
  * gpt-oss:20b agent (retail) wrote its reply as raw JSON `{"role":"assistant",...}` → F8 text leak, T7 on every cut
  * gpt-oss:20b user-sim echoed the agent's greeting → F6 role confusion
  * Note: everything in `data/` now is local smoke-test data; delete it (`rm -rf data/raw data/full data/truncated data/verification data/manifest.csv`) before the real runs
- 18:05 Zaratan: logged in, code synced, 2-min GPU probe job (driver OK), setup + downloads started
- 19:25 smoke #1 failed at vLLM startup (BeeGFS imports + JIT); fixed and resubmitted as 24193312
- 19:35 live view added (handoff/live.py + hpc/mirror_live.sh); smoke #3 submitted as 24193482
- 20:05 GLM-4.7-Flash added (models.yaml port 8060, generation.yaml agent_models, docs/MODELS.md)
- 20:40 smoke passed; 3 airline jobs submitted; 1 trial; --tag/--seed added for later trial batches
- 20:50 GLM-4.7-Flash fixes: transformers-5 overlay (`overlays/tf5.tar`, GLM only) + `--moe-backend triton` (FlashInfer MoE JIT needs nvcc)
- 20:55 gpt-oss Harmony 500s ("Unexpected token 200002"): resample at temp 0.7 only on that error, logged to data/raw/<d>/<run>.resample.jsonl
- 21:00 ✅ airline / gpt-oss-20b done: 50 conversations (14 min, ~70 SU), mean reward 0.48, 125 cuts, 44 primary;
  task 20 = infrastructure_error (Harmony) → auto-retried by the next resume. Retail and telecom for gpt-oss-20b submitted.
- 21:10 ✅ airline / GLM-4.7-Flash done (job 24195742): probe 18/18, 50 conversations, mean reward 0.56, 0 fails, 1 Harmony resample (recovered)
- 21:10 ❌ retail / gpt-oss-20b (24195749): two of my jobs on one node collided in /tmp/rtomal → per-job staging dir `/tmp/$USER/job-$ID` (deleted on exit); resubmitted as 24195770
- 21:12 submitted: GLM retail (24195773) + telecom (24195774); Qwen3.5-122B airline (24195775, 3×H100, weights 119 GB downloaded)

### ✅ Stage 1 COMPLETE (1 trial) — 2026-11-21 23:55
| agent | airline (50) | retail (114) | telecom (114) |
|---|---|---|---|
| Qwen3.5-122B | 0.62 (2 lost) | 0.26 (2 lost) | 0.66 |
| Qwen3.6-27B | 0.70 | 0.39 (2 lost) | 0.73 |
| GLM-4.7-Flash | 0.56 | 0.23 | 0.77 |
| gpt-oss-20b | 0.48 | 0.15 (1 lost) | 0.24 |

**Final dataset: 1,112 conversations (7 lost to gpt-oss Harmony errors) → 3,225 cuts → 2,703 usable → 1,915 usable with a DB write still pending; all 3,225 fact-labelled. ~3.6k SU total.**
Report: `reports/datagen/datagen_report.pdf` (7 pages, 9 tables, 8 figures).

### Report + fact labels
- 📄 **`reports/datagen/datagen_report.pdf`**: paper-style report (7 tables, 6 figures, pipeline diagram, example cut), auto-generated by
  `/home/tomal/miniforge3/envs/ml312/bin/python -m handoff.report`; figures/tables are also saved separately for the paper.
- 🏷 `handoff/facts.py` + `hpc/facts.sbatch`: per-task fact extraction (identity/request/constraint/preference/claim/situation/behavior,
  db_recoverable) and per-cut labels (revealed / established_by_tool), judged by gpt-oss-120b. Tested locally; the full run starts after generation.
- Manifest now has `usable` (integrity-only; any Agent-A outcome) and `needs_write`; airline alone gives 246 usable cuts, 133 with a write pending.
- 23:00 fact labels for 2,557 cuts (gpt-oss-120b judge). Judge vs exact-string agreement on ID facts was 59.7%: the judge missed verbatim emails
  and the extractor merged names with ids → ID-token facts now use the string label. `data/facts/audit_sheet.csv` (72 rows) is for HUMAN validation.
- 23:00 FINDING: customers reveal ~5 facts already in their first turn (airline 5.4/5.4/5.7 at early/mid/pre-commit); ~2/3 are dialogue-only.
  What differs between cut points is agent-discovered tool information, not customer-revealed facts.
- final facts pass for the 122B cuts is queued (job 24196357, after the repair); then the PDF is regenerated.

### Stage 2 (handoff ablations)
- 2026-11-21: design drafted → [`docs/ABLATION_DESIGN.md`](docs/ABLATION_DESIGN.md) (9 handoff conditions, 589-cut main set, ≈10k SU estimate). tau2 hook for Agent B confirmed (`LLMAgent.get_init_state` override, no tau2 changes). Waiting on 3 decisions (§8).
- 2026-11-22: **Stage 2 inputs done → [`docs/STAGE2_DATA.md`](docs/STAGE2_DATA.md)** (guide for the collaborator who runs the ablations).
  * `tools`-only condition dropped (your decision) → 8 conditions: none, full, dialogue, note, struct, struct-C/T/P.
  * `handoff/write_handoffs.py`: all 2,703 usable cuts have all 8 handoffs; notes written by each Agent A's own model (prompt v2). Audit: `data/handoffs/SUMMARY.md` (0 missing, 0 failed).
  * Prompt v1 discarded: GLM-4.7-Flash continued the conversation instead of writing a note in 62% of cases → instruction repeated after the transcript + reply/tool-call check; all four writers regenerated.
  * `handoff/agent_b.py` + `handoff/resume.py` + `hpc/resume.sbatch`: Agent B runner on stock tau2. Zaratan smoke 24199972: 24/24 runs ok, ~0.4 SU/run.
  * Caveat: struct-P is a no-op on 58% of main-set cuts (empty Commitments) → `--skip-noop`.
  * Compute today: 935 SU (≈430 SU of it was the discarded v1 notes).
  * Package: `./package_stage2.sh` → `dist/handoff_stage2_<date>.tar.gz`.
  * Still open: human fact-label audit (`data/facts/audit_sheet.csv`, 72 rows → `./run.sh facts audit-score`).



### Stage 2 rebuild — 2026-11-23 (local, no GPU)
- Repo rebuilt around the Stage-2 code; midterm archived (`archive/midterm/`, tag `midterm-v1`). tau2 pinned at
  `768f3d8` in `external/tau2-bench` (the old local checkout was `5ade54e`, a different version). Runbook: `docs/STAGE2_PLAN.md`.
- **Agent A success** (1 trial): per conversation 46.0% (Qwen3.5-122B 49.8, Qwen3.6-27B 58.7, GLM 51.1, gpt-oss-20b 24.5);
  on the 1,915 write-set cuts 36.4% (35.6 / 49.1 / 38.5 / 8.9). Airline drops from 59.6% to 28.1% on the write set
  because many airline successes are correct refusals (no write left for B).
- **Why counts differ per model:** cuts are cut from each model's OWN conversation (window = before that model's first
  write); usable needs a clean prefix (gpt-oss-20b loses 381/794, mostly tool errors in telecom); main needs that
  model to succeed. Main set per model 147/248/176/18 cuts over 49/83/59/6 tasks.
- **Success-only overlap:** of 201 write tasks, 119 have a main-set cut for >= 1 model, 17 for >= 3 models, 1 for all 4.
  So "successful cases only" works within a model (Exp 1, U/F) but not across models -> Exp 2 uses a shared
  `crosswrite` sample (every model writes for the same 100 cuts) and an `exp2` receiver sample.
- **Fact labels repaired:** 1,667 of 24,087 revealed labels and 830 tool labels changed; 0 monotonicity violations left
  (was 916 facts, 11.2%). Judge evidence indices point to the right message role in 99% of cases.
- **Fact survival (string level, facts with concrete values only):** struct keeps identifiers far better than note
  (F-id: Qwen3.6-27B 95% vs 68%; gpt-oss-20b 77% vs 63%). U facts with values survive 90-97%; preferences ~70%.
- **Smoke-test re-scoring (24 runs, airline task 16):** `full` early failed by the confirm-then-stop artifact;
  `struct-C` pre_commit booked business instead of economy (a U fact lost) and the customer caught it.
- New code: `grace.py`, `score.py`, `sample.py`, `fact_survival.py`, `ablate_facts.py`, `analyze.py`, `annotate.py`,
  `hpc/llm.sbatch`; `resume.py` (`--repeats --grace --sample`, overlays), `write_handoffs.py` (`--add-derived --crosswrite`),
  `facts.py` (`repair`). 16 tests pass.
- Annotation jobs A (425 facts), B (200), C (240, string-level; regenerate after the judge run) are ready in `data/annotation/`.
