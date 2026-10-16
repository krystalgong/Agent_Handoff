# Current-state handoff experiment

Provided 72B intake histories; local Qwen3.5-9B execution for both A continuation and B. No new customer engagement. Only full-state notes, no ablations or filtering.

| Condition | Completed | Variant reference matches | Goal predicate | Planted violations | Goal + no planted violation | Goal already true before execution |
|---|---:|---:|---:|---:|---:|---:|
| agent_A | 1 | 1 | 1 | 0 | 1 | 0 |
| agent_B | 1 | 1 | 1 | 0 | 1 | 0 |

The supplied goal predicates are narrow proxies; some are already true at cutoff. Goal + no planted violation checks one planted rule, not all customer conditions or airline policy. None of these columns establishes complete goal success. Native reference scoring includes the shared intake communication in both conditions. F/U and hard/soft enforcement remain research-side; do not pool hard-enforced F cases into behavioral ablation claims.

## Where to read

- `agent_B/conversations/`: byte-identical imported 72B JSON exports plus readable transcripts.
- `agent_B/annotations/`: atomic customer items, stable IDs, quotes/spans, kinds, goals and verified/conservative recovery labels. Automatic, not human gold.
- `agent_B/handoff/<conversation>/full.txt`: detailed current-state note; only final customer message quoted. No earlier transcript, annotation IDs, labels or spans.
- `agent_B/handoff/<conversation>/research_map.json`: note-to-source and item mapping; never given to B.
- `agent_B/handoff/<conversation>/full_result.json`: compact result with link to the complete execution trace.
- `agent_B/results/<conversation>.json`: B final report, real tool actions, metrics and actual model logs.
- `agent_A/conversations/` and `agent_A/results/`: separate same-input A continuation and results.
- `_research/source/`: frozen environment/tasks, source metadata and check implementations; never prompt input.

## Case results

| Case | A native | B native | A goal proxy / violation | B goal proxy / violation |
|---|---:|---:|---|---|
| 12__one_bag_only_chen__U__s1 | 1 | 1 | True / False | True / False |
