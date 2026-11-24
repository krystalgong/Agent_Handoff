# Model selection — literature review (2026-11-21)

> **Project decision (2026-11-21): open-weight models only, no paid APIs.**
> The agents, the user simulator and tau2's evaluation judges (NL-assertion and semantic-communicate) all run on
> vLLM on Zaratan. Active roster (`configs/generation.yaml`):
> - agents: **S-open** `Qwen3.5-122B-A10B-FP8` · **M** `Qwen3.6-27B` · **M (2nd family)** `GLM-4.7-Flash` · **W** `gpt-oss-20b`
>   GLM-4.7-Flash (added 2026-11-21) gives a third model family (Qwen / OpenAI / Z.ai) for cross-model handoffs.
>   Model card: τ²-Bench 79.5, but measured with extra user prompts and airline fixes, so not comparable.
>   Served with `--tool-call-parser glm47 --reasoning-parser glm45`, temperature 0, max_tokens 16384.
> - fixed user simulator and judge: `gpt-oss-120b`
>
> The API models listed below are kept only as literature context.
>
> **Tool-calling gate.** `handoff/probe_tools.py` runs before each generation job. Local Ollama results
> (2026-11-21, 15 probes, real domain tools and policy):
>
> | model | tool-selection | chained (reuse an id from a tool result) | text leaks | gate |
> |---|---|---|---|---|
> | gpt-oss:20b | 1.00 | 1.00 | 0 | pass |
> | qwen3:14b | 1.00 | 1.00 | 0 | pass |
> | gemma4:12b | 0.55 | **0.00**: repeats the previous call instead of using its result | 0 | **fail** |
>
> These are Ollama runs, so the chat template can matter (gemma's chained failures may be partly a template
> issue). Re-probe each model as served by vLLM on Zaratan; `gen.sbatch` does this automatically.

Source: leaderboard submission files in `external/tau2-bench/web/leaderboard/public/submissions/`
(also at https://taubench.com), model cards, and arXiv. Items marked *(unverified)* still need checking.

## 1. tau2 leaderboard reference points (text, pass^1)

These are tau2 **v1.0.1** numbers with user simulator `gpt-5.2` (low reasoning) and 4 trials.
They are **not** directly comparable with the v2.0 code we use (see the note at the end).

| Model | Airline | Retail | Telecom |
|---|---|---|---|
| Qwen3.5-397B-A17B | 81.5 | 84.4 | 97.8 |
| Claude Opus 4.5 (high) | 84.0 | 79.6 | 92.3 |
| GPT-5.2 (high) | 83.0 | 81.6 | 89.7 |
| GPT-5.2 (no reasoning) | 52.5 | 75.0 | 57.2 |
| Gemini 3 Flash (high) | 82.5 | 76.8 | 91.2 |
| GLM-5 | 82.5 | 73.7 | 86.8 |
| Claude Sonnet 4.5 | 72.0 | 72.4 | 84.9 |

Older references (v0.1.3, user `gpt-4.1`): GPT-4.1 56.0 / 74.0 / 34.0; GPT-4.1-mini 48.7 / 61.4 / 48.9; Kimi-K2 56.5 / 70.6 / 65.8.

- The newest frontier models (Claude 5.x, GPT-5.5/5.6) only have `banking_knowledge` scores.
- **Telecom is near the ceiling** for strong agents. Airline and retail leave the most room to see handoff effects.

## 2. Candidate roster

### (a) Frontier API models
| Model | Notes |
|---|---|
| `claude-sonnet-5-5` | Strong tier "S". Don't send `temperature` to new Claude models (the API rejects it); our config drops it. |
| `claude-haiku-5-5` | Cheap API agent. |
| `claude-opus-5-5` | Ceiling reference, run on a subset only. |
| `gpt-5.2` (low) | The user simulator used by every 2026 leaderboard entry. |

### (b) Open-weight models that fit on 1–4×H100 80GB (vLLM, Zaratan)
| HF repo | Size | vLLM tool parser | Published tau score |
|---|---|---|---|
| `Qwen/Qwen3.6-27B` | 27B dense | `qwen3_coder` | — (tier "M") |
| `Qwen/Qwen3.5-122B-A10B` (FP8 on H100) | 125B MoE (10B active) | `qwen3_coder` + `--reasoning-parser qwen3` | TAU2 79.5 (self-reported) |
| `openai/gpt-oss-120b` | 117B MoE, fits on 1×80GB | `openai` | *(unverified)* |
| `zai-org/GLM-4.7-Flash` | 31B MoE | `glm47` | τ² 79.5 (self-reported) |

### (c) Weak or small agents (to make handoff-quality differences visible)
| HF repo | Size | Parser | Published score |
|---|---|---|---|
| `openai/gpt-oss-20b` | 21B MoE | `openai` | τ² 47.7 |
| `google/gemma-4-E4B-it` | ~4.5B | `gemma4` *(unverified flag)* | Tau2 42.2 |
| `Qwen/Qwen3.5-9B` | 9B | `qwen3_coder` | TAU2 79.1 (self-reported; may not actually be weak) |

These are also available locally through Ollama for smoke tests: `qwen3:14b`, `gpt-oss:20b`, `gemma4:12b`, `qwen3.6`.

## 3. Recommended pairing matrix

Tiers (open-weights only): **S** = `Qwen3.5-122B-A10B`, **M** = `Qwen3.6-27B`, **W** = `gpt-oss-20b`.

| A → B | S | M | W |
|---|---|---|---|
| S | core | core | core |
| M | core | core | optional |
| W | core | optional | core |

- The diagonal cells are same-model handoffs.
- Each receiver also gets two controls:
  - *no-handoff*: A finishes alone, using the full conversation.
  - *full-transcript*: B receives the raw prefix, as an upper bound.
- Ablations over handoff format are crossed only on the S→S, M→M and W→S cells.

**User simulator:** fixed across all cells as the frozen-weights `gpt-oss-120b`, served on Zaratan (decided: no paid APIs). Robustness check: re-run about 20% of tasks with the other simulator, since the user LLM alone moves scores by up to 9 points (paper 12 below).

## 4. Related work

All links were found by the review agent and still need to be verified before citing.

1. HSC-Bench — task takeover across agent handoffs: https://arxiv.org/abs/2610.36523 (closest to our setup)
2. "When 'Must' Becomes 'Maybe'" — compressed handoffs drop upstream constraints: https://arxiv.org/abs/2608.24569
3. Handoff Debt — coding-agent takeover under four handoff views: https://arxiv.org/abs/2606.02875
4. The Handoff Tax — cheap↔strong model handoffs; full trajectory vs. compaction: https://arxiv.org/abs/2608.24358
5. AgentBaton — handoff direction and the medium used to transfer context: https://arxiv.org/abs/2610.35959
6. "Do Not Restart" (CFRC) — stateful tool-agent handoffs and pending commitments: https://arxiv.org/abs/2609.13800
7. "New Model, Old Habits" (DASH) — the receiver copies the sender's behaviour: https://arxiv.org/abs/2610.19712
8. ACON (agent context compression): https://arxiv.org/abs/2510.00615
9. ReSum: https://arxiv.org/abs/2509.13313 · MEM1: https://arxiv.org/abs/2506.15841
10. MemGPT: https://arxiv.org/abs/2310.08560 · recursive dialogue summarization: https://arxiv.org/abs/2308.15022
11. MAST — why multi-agent LLM systems fail: https://arxiv.org/abs/2503.13657
12. Lost in Simulation — the user-simulator confound: https://arxiv.org/abs/2601.17087
13. τ²-bench: https://arxiv.org/abs/2506.07982 · τ-bench: https://arxiv.org/abs/2406.12045

## Version note

We use tau2 **v2.0** (commit `768f3d8`). Its retail and telecom tasks were reviewed and partly replaced, and communicate-info is scored by a semantic judge. Our numbers are therefore internally consistent but not leaderboard-comparable. To compare with the board, re-pin `external/tau2-bench` to the `v1.0.1` tag.
