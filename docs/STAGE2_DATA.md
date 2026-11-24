# Stage 2 data: handoffs for the Agent B ablations

This is the guide for running the handoff ablations. The design and its rationale are in
[`ABLATION_DESIGN.md`](ABLATION_DESIGN.md). Everything here is open-weight; no API keys are needed.

## 1. What you get
| path | what | count |
|---|---|---|
| `data/truncated/<domain>/<run>/<policy>/<cut>.json` | the cut: tau2 task, write-free prefix, held-out continuation (Stage 1) | 3,225 |
| `data/manifest.csv` | one row per cut: `usable`, `primary`, `needs_write`, scenario, source reward, file | 3,225 |
| `data/facts/cuts/.../<cut>.json` (+ `.txt` to read), `data/facts/tasks/<domain>/<task>.json` (+ `.txt`), `data/facts/cut_facts.csv` | fact labels per cut (revealed / established by tool / db-recoverable); `./run.sh facts render` rebuilds the `.txt` | 3,225 |
| **`data/handoffs/<domain>/<run>/<policy>/<cut>.json`** | **the 8 handoff conditions for that cut** (+ `.txt` to read) | 2,703 usable cuts, all complete |
| `data/handoffs/SUMMARY.md` | audit: completeness, retries, note lengths, empty sections per writer | |
| `handoff/agent_b.py`, `handoff/resume.py`, `hpc/resume.sbatch` | the tested Agent B runner | |

`<run>` is `<agent A>__user-gpt-oss-120b`; Agent A ∈ {qwen3.5-122b-a10b, qwen3.6-27b, glm-4.7-flash, gpt-oss-20b}.

### Cut sets (filter `data/manifest.csv`)
| set | rule | cuts | use |
|---|---|---|---|
| `main` | `primary & needs_write` | 589 | content/structure ablation: A succeeded from the same state, so a B failure is the handoff's fault |
| `write` | `usable & needs_write` | 1,915 | position and model analyses |
| `usable` | `usable` | 2,703 | everything that passed integrity checks |

## 2. Handoff file format (`data/handoffs/…/<cut>.json`)
```json
{
  "cut_id": "airline/qwen3.6-27b__user-gpt-oss-120b/10__trial0__early",
  "agent_a": "qwen3.6-27b", "writer_model": "qwen3.6-27b", "writer_llm": "hosted_vllm/Qwen/Qwen3.6-27B",
  "latest_customer_message": "Sure thing, my user ID is liam_khan_2521.",
  "conditions": {
    "none": "", "full": null, "dialogue": "Transcript of the conversation so far ...",
    "note": "<free-form note by A>", "struct": "## Customer-stated\n- ...\n\n## Tool-verified\n- ...",
    "struct-C": "...", "struct-T": "...", "struct-P": "..."
  },
  "struct_json": {"customer_stated": [], "tool_verified": [], "commitments": [], "next_step": ""},
  "raw": {"note": "...", "struct": "..."}, "attempts": {"note": 1, "struct": 1}, "words": {"note": 156, "...": 0}
}
```
| condition | B sees | built by |
|---|---|---|
| `none` | nothing (lower bound) | – |
| `full` | the native prefix messages, i.e. exactly A's context (upper bound) | – |
| `dialogue` | customer/agent text only; tool calls and results removed | deterministic |
| `note` | free-form note by A's own model, ≤ 300 words | A's model, temperature 0 |
| `struct` | Customer-stated / Tool-verified / Commitments and confirmations / Next step, ≤ 300 words | A's model, temperature 0 |
| `struct-C`, `struct-T`, `struct-P` | `struct` with one section deleted (Customer, Tool, Promises) | deterministic from `struct` |

The writer prompts are `NOTE_SYS` / `STRUCT_SYS` + `FINAL_NOTE` / `FINAL_STRUCT` in `handoff/write_handoffs.py`
(`prompt_version: 2` in every file). The writer sees the domain policy and the whole prefix including tool
results, and is told B will see only the note and the customer's latest message. Quality gates, applied to all
four writers identically:
- `struct` must parse as JSON with the section keys.
- `note` must not read like a reply to the customer or a tool call (`check_note`).
- A failing output is re-sampled at temperature 0.7, up to 4 attempts; the count is in `attempts`.

Prompt v1 put the instruction only in the system prompt. GLM-4.7-Flash then simply continued the conversation in
62% of its "notes" ("I've found your account, Mei! Let me look up…"), so v1 was discarded and every writer was
regenerated with v2. `data/handoffs/SUMMARY.md` (`./run.sh write_handoffs --summary`) audits all files.

**Empty sections make some ablations no-ops.** When A left a section empty, `struct-X` is identical to `struct`.
On the 589-cut main set: `struct-P` is a no-op on 339 cuts (58%; A often had promised nothing yet), `struct-T` on
63 (11%), `struct-C` never. `resume.py` records `ablation_noop` in every run and `--skip-noop` skips those runs; compare
`struct-X` against `struct` only on cuts where the section was non-empty.

### Added 2026-11-23 (see STAGE2_PLAN.md)
| condition | B sees | built by |
|---|---|---|
| `transcript` | the whole prefix (dialogue + tool calls + results) as text in the handoff: same information as `full`, through the handoff channel | deterministic |
| `struct+tools`, `note+tools` | `struct` / `note` + every tool call and verbatim result A made | deterministic |
| `note-U`, `note-F`, `note-placebo`, `note+U`, `struct-U`, `struct-F`, `struct-placebo` | fact-level edits of A's own handoff (`data/ablations/`) | gpt-oss-120b editor, verified |
| `note@<W>`, `struct@<W>` | handoff written by model W for a cut of qwen3.6-27b (`data/crosswrite/<W>/`) | model W |

## 3. How Agent B is run (`handoff/agent_b.py`)
- tau2 (unmodified, `external/tau2-bench` @ `768f3d8`) replays the prefix into the **environment** and the
  **user simulator**; the simulated customer keeps the true history and does not know the agent changed.
- B is tau2's stock `LLMAgent` with a replaced context. For `full` it is exactly the stock agent. Otherwise the
  system prompt is tau2's agent prompt + a takeover instruction + `<handoff>…</handoff>`, and B's first user turn
  is `latest_customer_message` verbatim (every condition, including `none`).
- About 57% of cuts end right after A's tool results. B never made those calls, so it cannot see them as tool
  messages; what A learned from them reaches B only through the handoff. Expect B to repeat lookups.
- Scoring: tau2's own evaluator (DB state + COMMUNICATE / NL assertions), with the judges redirected to the
  open `gpt-oss-120b` exactly as in Stage 1 (`handoff/tau2_launch.py`).

## 4. Running
```bash
# local smoke (Ollama on a workstation; slow, ~5-8 min per run)
./run.sh resume --b-model local-qwen3-14b --user local-gpt-oss-20b --judge local-gpt-oss-20b \
    --cuts airline/glm-4.7-flash__user-gpt-oss-120b/39__trial0__early --conditions none note

# Zaratan: B + user simulator on one node; resubmit the same command to continue a timed-out job
sbatch --export=ALL,B_MODEL=qwen3.6-27b,RESUME_ARGS="--a-model qwen3.6-27b --set main --conditions all" hpc/resume.sbatch
sbatch --gres=gpu:h100:3 --export=ALL,B_MODEL=qwen3.5-122b-a10b,RESUME_ARGS="--set main --conditions full note struct" hpc/resume.sbatch
```
`resume.py` options: `--set main|write|usable`, `--a-model`, `--domain`, `--cuts <ids>`, `--conditions all|<names>`,
`--limit N`, `--seed` (default 300), `--workers`. Existing outputs are skipped. A run that crashes is logged in
`data/resume/_failures.jsonl` and retried on the next invocation.

### Outputs
- `data/resume/<domain>/<A>__to__<B>/<condition>/<cut>.json`: `meta` (reward, termination, B turns, B tool
  calls, handoff words, …) + the full tau2 `simulation` (messages, `reward_info` with the DB/COMMUNICATE breakdown).
- `.txt` next to it: the handoff B saw, then the whole conversation with a `HANDOFF CUT (Agent B starts here)` line.
- `data/resume/results.csv`: one row per run (`./run.sh resume --table` rebuilds it).

## 5. Analysis notes
- In `simulation.messages`, messages `[0, meta.n_prefix_messages)` are the prefix and the rest are B's part.
- The COMMUNICATE check scans the whole conversation, including A's prefix messages. That is the same for
  every condition on a given cut, so paired comparisons are fair, but absolute rewards are not "B alone".
- Re-asks: compare B's questions with `data/facts/cuts/.../<cut>.json` (`revealed` facts; for identifiers use
  `string_check` when it is not null, as in `handoff/facts.py: table`).
- Redundant lookups: B's read calls whose (name, arguments) already appear in the cut's `prefix_messages`.
- **Simulated-customer stop.** gpt-oss-120b sometimes ends the chat (`###STOP###`) when B asks for one more
  confirmation before a write, so the write never happens and DB = 0 (seen in the smoke test, `full` condition).
  It can hit any condition. Report it, e.g. as the share of `user_stop` runs with no write after a confirmation request.
- `none` runs end fast: B re-asks for identification and the customer often stops after a couple of turns.

## 6. Smoke test and measured cost
Zaratan job 24199972 (2026-11-22): B = GLM-4.7-Flash on its own first 3 main-set cuts (airline task 16 at
early / mid / pre_commit) × 8 conditions = 24 runs, 24 ok, 0 failures, 0 empty-output re-samples.
Rewards by condition: `full` 1/3, `none` 0/3, `dialogue` 1/3, `note` 1/3, `struct` 1/3, `struct-C` 0/3, `struct-T` 2/3,
`struct-P` 2/3. (Three cuts of one task: a pipeline check, not a result.)

Cost: 13 min wall time for the job, including about 4 min to start both vLLM servers; runs took 17–116 s each,
with 16 in parallel. About **0.4 SU per B run** at steady state on 2×H100 (288 SU/h), plus about 20 SU of startup per job.
So the main set with all 8 conditions and one B model is ≈ 4.7k runs ≈ 2k SU. Larger B models (Qwen3.5-122B on 3 GPUs,
Qwen3.6-27B with its long reasoning) will cost more per run; measure before planning big jobs.
