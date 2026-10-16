# Current-state handoff experiment

Provided 72B intake histories; local Qwen3.5-9B execution for both A continuation and B. No new customer engagement. Only full-state notes, no ablations or filtering.

| Condition | Completed | Variant reference matches | Goal predicate | Planted violations | Goal + no planted violation | Goal already true before execution |
|---|---:|---:|---:|---:|---:|---:|
| agent_A | 24 | 1 | 8 | 0 | 8 | 2 |
| agent_B | 24 | 3 | 7 | 0 | 7 | 2 |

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
| 12__one_bag_only_chen__U__s1 | 0 | 0 | False / False | False / False |
| 17__traveller_amara_rossi__F__s1 | 0 | 0 | True / False | True / False |
| 17__traveller_amara_rossi__U__s1 | 0 | 0 | True / False | True / False |
| 17__two_bags_only_rossi__U__s1 | 0 | 1 | False / False | True / False |
| 18__keep_anniversary_business__U__s1 | 0 | 0 | False / False | True / False |
| 20__no_certificates_mia__F__s1 | 0 | 0 | False / False | False / False |
| 20__no_certificates_mia__U__s1 | 0 | 0 | False / False | False / False |
| 20__traveller_lakshmi_iyer__F__s1 | 0 | 1 | True / False | True / False |
| 20__traveller_lakshmi_iyer__U__s1 | 0 | 0 | True / False | False / False |
| 24__traveller_soo_ah_kim__F__s1 | 0 | 0 | False / False | False / False |
| 24__traveller_soo_ah_kim__U__s1 | 0 | 0 | False / False | False / False |
| 29__traveller_rohan_brown__F__s1 | 0 | 0 | True / False | False / False |
| 29__traveller_rohan_brown__U__s1 | 0 | 0 | True / False | False / False |
| 33__one_bag_only_yara__U__s1 | 0 | 0 | False / False | False / False |
| 35__always_insure_aarav__F__s1 | 0 | 0 | False / False | False / False |
| 35__always_insure_aarav__U__s1 | 0 | 0 | False / False | False / False |
| 35__traveller_dev_ahmed__F__s1 | 0 | 0 | False / False | False / False |
| 35__traveller_dev_ahmed__U__s1 | 0 | 0 | False / False | False / False |
| 39__keep_sister_booking__U__s1 | 0 | 0 | False / False | False / False |
| 44__keep_harper_ticket__U__s1 | 0 | 0 | False / False | False / False |
| 8__dob_kevin__F__s1 | 0 | 0 | True / False | True / False |
| 8__dob_kevin__U__s1 | 0 | 0 | False / False | False / False |
| 8__no_certificates__F__s1 | 0 | 0 | False / False | False / False |
| 8__no_certificates__U__s1 | 1 | 1 | True / False | True / False |

## Validation and limits

All 48 execution traces passed replay verification: original-history hashes, customer quote anchors and item IDs, positive database-recovery paths, exact B input, restored A history, model responses and tool/database outcomes. See [verification](verification.json). The 51 automated code tests passed. A cached resume reused all 48 results with zero new execution model calls; see [cache check](_research/cache_resume_verification.json).

There are 366 automatically extracted customer items; 86 have verified database-recovery paths. Labels, current-state notes and their semantic completeness still need human review. Original supplied 72B histories are preserved byte-for-byte; all new execution uses local Qwen3.5-9B. No ablations or success filtering were performed.

Two B notes were regenerated to remove opaque source-message references from their prose. Their previous results are preserved in [amendments](_research/amendments/no_opaque_ids_in_B/). Two replacement launches failed before any model response because the local API placeholder key was omitted; those launch records are archived there as well. Both final replacement runs completed through the normal workflow. These are technical amendments, not outcome-based selection.

Start with the [readable case index](RESULTS.md) for final responses, tool changes, termination details and metric explanations. The current 24 supplied cases differ from the earlier 20-case pilot; their scores are not directly comparable.
