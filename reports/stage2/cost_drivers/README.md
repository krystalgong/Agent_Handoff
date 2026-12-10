# What drives execution time and token differences?

Deeper descriptive accounting on 1224 exact structured/free-form pairs across 106 tasks, seed 311. The same common cohort is used throughout all four panels; 31 of the original 1255 pairs lack usable common token accounting. No LLM experiments, original labels or human decisions were changed.

![Execution-cost drivers](13_execution_cost_drivers.png)

The figure deliberately has no embedded title, subtitle or bottom commentary. Every saving is free-form minus structured: positive means structured uses less. Whiskers are 95% task-clustered percentile bootstrap intervals, not individual-run ranges.

## Findings

- **Prompt tokens account for 98.9% of the net mean token reduction.** Prompt saving +4,611.49 [+2,291.64, +6,842.36]; completion saving +51.94 [-62.03, +164.05]; total saving +4,663.43 [+2,271.42, +6,948.70]. This is additive accounting of recorded API usage, not a causal attribution to retrieval. Prompt totals include context, policy, tool definitions/results and repeated history across calls.
- **The pattern persists in the both-checker-pass subset.** 630 pairs have token savings +5,718.67 [+3,140.33, +8,248.44]. This is an outcome-selected descriptive subset, not proof of equal substantive quality or a causal efficiency benefit.
- **Repeated A lookups account for 77.4% of the net mean read-call reduction.** Repeated saving +0.38 [+0.29, +0.48]; other read-call saving +0.11 [+0.02, +0.20]; total read saving +0.49 [+0.36, +0.63]. A repeat means the same tool and serialized arguments appeared in A's prefix. These are recorded read/non-write attempts; success, necessary recovery and correct use are not established by a matching call.
- **Lower token use and lower wall time are different outcomes.** The receiver panel compares relative reductions on the same measured pairs within each receiver, with jointly resampled reference denominators. Wall time is noisy under concurrent serving and depends on receiver/serving behavior. An interval crossing zero is uncertainty, not evidence of no difference. No token price or monetary cost is inferred.

## Full outcome-stratum accounting

| Free-form / structured checker outcomes | Pairs / tasks | Mean token saving [95% task-cluster CI] |
|---|---:|---|
| Pass / pass | 630 / 101 | +5,718.67 [+3,140.33, +8,248.44] |
| Pass / fail | 170 / 75 | +16,660.64 [+9,000.71, +23,481.69] |
| Fail / pass | 152 / 74 | -13,780.79 [-20,021.88, -7,312.66] |
| Fail / fail | 272 / 84 | +5,028.13 [-452.78, +10,710.58] |

Showing all four groups prevents presenting early termination or a new checker failure as an unqualified efficiency gain. Conditioning on outcomes is post-treatment selection: the both-pass subset cannot establish a causal quality-preserving improvement, and checker passes are not human-confirmed substantive successes.

## Receiver-relative savings

| Receiver | Metric | Pairs / tasks | Reduction in pooled mean resource (%) [95% CI] |
|---|---|---:|---|
| qwen3.5-122b-a10b | tokens | 299 / 103 | +8.22 [+3.08, +12.95] |
| qwen3.5-122b-a10b | seconds | 299 / 103 | +6.56 [-7.86, +19.43] |
| qwen3.6-27b | tokens | 317 / 106 | +5.31 [+0.19, +9.95] |
| qwen3.6-27b | seconds | 317 / 106 | +6.62 [+0.63, +12.35] |
| glm-4.7-flash | tokens | 305 / 105 | +3.79 [-1.82, +9.52] |
| glm-4.7-flash | seconds | 305 / 105 | +5.85 [+0.27, +11.42] |
| gpt-oss-20b | tokens | 303 / 106 | +6.93 [-0.58, +13.76] |
| gpt-oss-20b | seconds | 303 / 106 | -1.78 [-7.60, +4.11] |

Relative saving is 100 × (sum free-form − sum structured) / sum free-form within the receiver, not a mean of per-run ratios. The bootstrap jointly resamples task-level numerator and denominator, keeping model/writer/cut copies of a task together. Values can differ from earlier summaries using all 1,255 wall/read pairs because this figure fixes the common cohort at 1,224 token-usable pairs.

## Reproduction and limitations

All absolute intervals reuse handoff.analyze.boot_ci via format_timing.summarize; relative intervals use the same domain/task percentile-resampling principle. There are 2,000 resamples, with no multiple-comparison correction; findings are exploratory. Means are run-weighted, and source conversations were selected for original A success. Formats contain separately written content, so this is not a pure formatting intervention. No historical model/configuration or initial-DB equivalence is newly certified.

Recorded execution usage excludes intake, handoff generation, scheduler waiting and model startup. Cached-token pricing, actual monetary cost, peak memory and GPU-hours were not measured. Known unsaved resample usage is excluded; the scored table is not an independently complete per-call accounting of every historical request.

[PNG](13_execution_cost_drivers.png) · [PDF](13_execution_cost_drivers.pdf) · [SVG](13_execution_cost_drivers.svg). Data: paired_accounting.csv (exact run paths), accounting_summary.csv, outcome_conditioned_tokens.csv, relative_resource_savings.csv and excluded_pairs.csv.

```bash
MPLCONFIGDIR=/tmp/agent-handoff-cost-drivers-mpl /fs/cml-scratch/andyxu55/miniconda/envs/watermark_eval/bin/python -m handoff.cost_drivers --root .
python -m unittest discover -s tests -p test_cost_drivers.py
```
