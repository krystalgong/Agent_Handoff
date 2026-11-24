# Stage 2 design: what must survive the handoff? (2026-11-22; inputs built, runs are the collaborator's)

Data, file formats and how to run: [`STAGE2_DATA.md`](STAGE2_DATA.md). Measured cost is ~0.4 SU per B run (GLM-4.7-Flash), not the ~1 SU estimated in §6.

Stage 1 gave us 3,225 cuts. Each one is a write-free prefix of an Agent-A conversation, labelled with the
facts the customer revealed and the facts A's tool calls established. Stage 2 resumes every cut with
Agent B under a controlled handoff and measures whether B still finishes the task.

## 1. Research questions
1. **Content.** Which kind of information has to reach B: (a) facts the customer stated that exist only in the
   dialogue, (b) facts A found through tool calls, or (c) A's commitments and the customer's confirmations?
2. **Structure.** With the same content, does a structured handoff beat a free-form note?
3. **Position.** Does the answer change between `early`, `mid` and `pre_commit` cuts?
4. **Models.** Is a handoff written by a weak A worse for B than one written by a strong A, and does a weak B
   need a richer handoff?

The Stage 1 fact labels predict the answer to RQ1: the customer-revealed facts are already there at the early
cut (about 5 of them), and what grows between cut points is the tool-established and promise information.
That is a testable prediction, not a result.

## 2. Handoff conditions (what B sees in place of the raw prefix)
B always gets the domain policy and its tools. The user simulator always keeps the true history.

| id | condition | built by | tests |
|---|---|---|---|
| `none` | no handoff: "you are taking over a customer chat in progress" | – | lower bound |
| `full` | raw prefix: all dialogue, tool calls and tool results | deterministic | upper bound |
| `dialogue` | prefix with tool calls and tool results removed | deterministic | RQ1 (b) is missing |
| `note` | free-form handoff note written by A | A's model | realistic baseline, RQ2 |
| `struct` | A fills a fixed schema: Customer-stated / Tool-verified / Commitments / Next step | A's model | RQ2 |
| `struct−C` | `struct` with the Customer-stated section removed | deterministic edit | RQ1 (a) |
| `struct−T` | `struct` with Tool-verified removed | deterministic edit | RQ1 (b) |
| `struct−P` | `struct` with Commitments removed | deterministic edit | RQ1 (c) |

Notes:
- The three `struct−X` conditions remove a section from the *same* note, so the only difference is that one
  section. This is a cleaner test of content than asking A to write three different notes.
- `dialogue` needs no LLM, so it tests content without any writer noise. (A `tools`-only condition was dropped as unrealistic, 2026-11-22.)
- `note` and `struct` are written once per cut by A's own model at temperature 0 and stored in
  `data/handoffs/`, so every B model reads the same note.
- Optional `oracle`: a `struct` note filled from the fact labels and the tool results instead of by A. It
  separates *what* is in a note from *how well A wrote it*. Add it only if `struct` < `full` by a clear margin.

## 3. Evaluation set
- **Main set:** cuts that are `primary` (A got reward 1 and every check passed) and `needs_write` (a DB write is
  still left for B). Size: **589** (airline 76, retail 207, telecom 306). Because A succeeded from the same state,
  a failure by B can be attributed to the handoff.
- **Extension:** all `usable` + `needs_write` cuts (1,915). Use these for the position and model analyses, where
  more data per cell matters more than A having succeeded.

## 4. Metrics
Per B run:
- **Task success:** tau2 reward (DB state + communicate / NL-assertion judges, same open judge as Stage 1).
- **Re-ask rate:** B asks the customer for a fact the fact labels mark as already revealed before the cut.
- **Redundant lookups:** B repeats a read tool call whose result is already in the prefix.
- **Broken commitments:** B contradicts something A promised or the customer confirmed (judged).
- **Cost:** turns and tokens until completion; handoff length relative to the prefix.

Per handoff note (`note`, `struct`): **fact recall by type**, i.e. which labelled facts survive into the note
(string match for identifiers, judge for the rest, as in Stage 1).

**Main analysis:** a logistic regression of B's success on per-type fact survival, controlling for domain, cut
position and the A/B models. Its coefficients answer the title question directly. Conditions are compared on the same cuts
(McNemar). With 589 paired cuts we should detect differences of about 5–6 points; this estimate assumes about
20% of pairs disagree and will be re-checked after the pilot.

## 5. Model pairings
Four models: Qwen3.5-122B (S), Qwen3.6-27B (M), GLM-4.7-Flash (M), gpt-oss-20b (W).

- **Exp 1, content and structure:** all 8 conditions, **B = A** (same model), main set.
  8 × 589 ≈ **4.7k** B runs.
- **Exp 2, cross-model:** all 16 A→B pairs on `full`, `note` and `struct` only, using a stratified sample
  of 100 main-set cuts per A model (the off-diagonal pairs are new; the diagonal is reused from Exp 1).
  12 off-diagonal pairs × 3 × 100 = **3.6k** B runs.
- User simulator fixed: gpt-oss-120b. A robustness re-run on about 20% of cuts with a second simulator can
  come later.

## 6. Compute (estimates; the pilot will measure these)
Stage 1 cost about 1.4–2 SU per full conversation. A B run is shorter, so roughly 1 SU each, and writing
the notes costs very little (one call per cut).

| step | runs | ≈ SU |
|---|---|---|
| pilot: 1 pair (Qwen3.6-27B→itself), 50 cuts × 8 conditions | 400 | 350 |
| write notes (`note` + `struct`) for all 1,915 cuts × 4 A models' own cuts | 3.8k calls | 300 |
| Exp 1 | 4.7k | 4.5–5k |
| Exp 2 | 3.6k | 3.5–4k |
| **total** | | **≈ 9–10k** |

About 20k SU are left on the shared class account. If the budget is tight, Exp 2 can drop to 50 cuts per A
model (≈ 2k SU).

## 7. Implementation plan
1. `handoff/agent_b.py`: a tau2 agent class. tau2 replays `prefix_messages` into the environment and the user
   simulator as usual, but B's own LLM context is replaced by policy + the handoff for the condition.
   **Checked (tau2 `768f3d8`):** `Orchestrator.initialize` hands the filtered prefix to
   `agent.get_init_state(message_history=...)` (`orchestrator.py:559`). A subclass of `LLMAgent` that overrides
   `get_init_state` to ignore that history and add the handoff to the system prompt is enough, and tau2
   itself stays unmodified. The environment and the user simulator still get the true prefix.
   - Every cut ends where the agent speaks next, so the customer's latest message is the very end of the prefix. B sees
     that message verbatim in **every** condition (including `none`): a human taking over would see it too.
2. `handoff/write_handoffs.py`: writes `note` / `struct` with A's model; `struct−X` are derived from them.
3. `handoff/resume.py`: for each (cut, condition, B), runs B, then scores it with the Stage 1 judge.
   Outputs go to `data/resume/<domain>/<A>__to__<B>/<condition>/`.
4. `handoff/analyze.py`: computes the metrics in §4, runs the regression and adds a Stage 2 section to the report.
5. `hpc/resume.sbatch`: the same pattern as `gen.sbatch` (B model + user sim on 2 H100s).

## 8. Decisions needed
- Budget: the full plan (≈ 10k SU) or the reduced Exp 2 (≈ 8k SU)?
- Is it OK to run the pilot (≈ 400 SU) as soon as step 1 works?
