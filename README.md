# Airline handoff experiment

The active dataset is **[outputs/airline_72b](outputs/airline_72b/README.md)**. It uses the 24 supplied Qwen2.5-72B intake histories and their matching F/U task environments. Installed local Ollama Qwen3.5-9B creates automatic annotations/current-state notes and executes both A continuation and B. The new execution results are **not 72B execution results**.

Start with the [current results](outputs/airline_72b/REPORT.md), [readable case results](outputs/airline_72b/RESULTS.md), [Agent B folder](outputs/airline_72b/agent_B/README.md), [Agent A folder](outputs/airline_72b/agent_A/README.md), [state-note template](docs/current_state_template.txt), and [workflow guide](docs/current_state_workflow.md).

```text
outputs/airline_72b/
  agent_B/
    conversations/                  # supplied raw histories (.json and .txt)
    annotations/                    # itemized customer labels and stable item IDs
      source_labels/                # original planted F/U labels, kept separate
      _research/                    # extraction/reconciliation logs and quote alignment
    handoff/<conversation>/
      full.txt                      # current-state note; exact B input
      research_map.json             # IDs/source references/offsets, never given to B
      full_result.json              # result summary + path to full trace
      README.md                     # ablations reserved for later, none generated
    results/<conversation>.json     # B tool trace, final response and metrics
      model_calls/<conversation>/   # actual execution requests/responses

  agent_A/
    conversations/                  # byte-identical copies of the same inputs
    results/<conversation>.json     # continued A, no new customer interaction
      inputs/                       # restored A message state
      model_calls/                  # actual A execution requests/responses
  REPORT.md                         # paired results (updates as cases finish)
  summary.json
  verification.json                 # replay/provenance verification, after run
  _research/                        # frozen task/database/policy snapshots and config
    source/original_conversations/  # untouched original import archive
```

A handoff contains detailed current-state sections, **not a transcript**. It preserves active requests, conditions, preferences, authorization scope, latest observed system facts and unresolved details, followed by **only the final customer message verbatim**. Earlier customer messages remain in raw histories and annotations. Automatic summaries and item status/classification require human review; the full-note condition is not a guarantee of perfect information extraction.

Only full notes are generated/executed. There are no ablated messages, success-only filtering or new customer simulator turns. Existing older datasets/results remain preserved. Earlier setup/pilot instructions are in [legacy v2 README](docs/legacy_v2_README.md).

## Run / resume

From this project directory, with local Ollama running:

```bash
# Terminal 1, only if the local server is not already running:
./scripts/ollama serve

# Terminal 2:
OPENAI_API_KEY=ollama LOGURU_LEVEL=CRITICAL LITELLM_LOCAL_MODEL_COST_MAP=True \
PYTHONPATH=tau2-bench/src tau2-bench/.venv/bin/python -m flight_data.state_workflow

# After completion:
LOGURU_LEVEL=CRITICAL LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONPATH=tau2-bench/src \
  tau2-bench/.venv/bin/python -m flight_data.verify_state_workflow

PYTHONPATH=tau2-bench/src tau2-bench/.venv/bin/python -m flight_data.summarize_state_results

# Tests and lint:
LOGURU_LEVEL=CRITICAL LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONPATH=tau2-bench/src \
  tau2-bench/.venv/bin/python -m pytest -q
PYTHONPATH=tau2-bench/src tau2-bench/.venv/bin/python -m ruff check flight_data tests
```

The default supplied task source is `/Users/lianchenggong/Desktop/agent-handoff-848n-handoff`; use `--source-repo PATH` when it moves. Tasks, database, policy and metadata are frozen under `_research/source` for each run. Use `--input PATH --output PATH` for another compatible imported dataset; `--limit 1 --output outputs/_debug/my_smoke` runs one case. A fresh output directory is required for changed sources, implementation or inputs. The explicit `PYTHONPATH` handles the project's move from its original installation path.

## Reading results correctly

- **Native reference match:** agreement with the supplied variant reference, diagnostic only. Both conditions include the same intake communication when scored.
- **Goal predicate:** the supplied narrow goal check. Some goals are already true before execution; the result includes that flag.
- **Planted violation:** the supplied targeted constraint check, which can count attempted writes. It does not check every customer condition or policy rule.
- **Goal + no planted violation:** conjunction of those two limited checks, not verified complete task success.
- **Final response:** what the model said, not proof an action happened. Inspect actual tool calls/results.

Verified complete-goal/policy success remains unset pending independent review. F/U and hard/soft enforcement are preserved research-side and should be analyzed separately. See [metric details and recoverability definitions](docs/current_state_workflow.md).
