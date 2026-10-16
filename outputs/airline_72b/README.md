# Active airline dataset

24 supplied 72B-generated intake histories. Local Qwen3.5-9B executes A continuation and B. See [paired results](REPORT.md), [readable case index](RESULTS.md), [Agent B](agent_B/README.md), [Agent A](agent_A/README.md), and [workflow guide](../../docs/current_state_workflow.md).

Use agent_B for conversations → annotations → handoff → results. agent_A holds the separate continuation results. The original import is preserved under `_research/source/original_conversations`; use `agent_B/conversations` as the canonical raw-history view. _research contains frozen environments and metadata. No ablation or success filtering.
