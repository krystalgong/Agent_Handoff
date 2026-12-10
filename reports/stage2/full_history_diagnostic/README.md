# Why full-history B differs from original A

Offline diagnostic of the exact 318 same-model full-history runs used in slide 1 (success-selected cross sample, seed 311). No agents were rerun or outcomes regraded. This report separates mechanically observed differences, existing reviewed evidence, and unresolved explanations. It does not apportion causal blame.

## Findings

| Model | Runs / tasks | B checker passes | Stock-proxy passes | Prefix matches | First agent message exactly matches A |
|---|---:|---:|---:|---:|---:|
| glm-4.7-flash | 100 / 51 | 78 | 72 | 100 | 62 |
| gpt-oss-20b | 18 / 6 | 11 | 11 | 18 | 14 |
| qwen3.5-122b-a10b | 100 / 46 | 85 | 79 | 100 | 67 |
| qwen3.6-27b | 100 / 61 | 76 | 75 | 100 | 88 |

Across all runs: 250/318 passes; 68 checker failures. Source A is 100% by selection. All 318 saved prefixes match their frozen source prefix after removing opaque tool IDs and telemetry. The first agent message matches A exactly in 231 cases. Tool-call/result IDs also match the source prefix in 318 cases. Text differences are strict lexical differences, not necessarily semantic errors.

**Full history has no takeover instruction in the current implementation.** `HandoffAgent.native` selects the stock system prompt and stock history initialization for `full`. Only written-note conditions get TAKEOVER. The full branch still shares the empty-output retry wrapper. Runtime source revisions, fully serialized API requests and historic decoding args were not frozen, so code inspection does not prove every historical request matched A.

**Original continuation and resumed continuation are different experimental trajectories.** The cut retains A’s held-out messages, but resume launches a new simulation with the prefix as initial message history. It does not replay A’s future replies. User and judge model names match by design; their future outputs are regenerated. Original generation defaults to seed 300 and resume here uses 311. This is a controlled full-context continuation baseline, not a bit-for-bit replay of A or an independently repeated A success-rate estimate.

**Stopping artifacts are observable but not a complete explanation.** 1/68 checker failures have the automatic confirm-stop-unexecuted flag; 20 runs use grace, 71 have customer stop rechecks and 5 have empty-output retries. These indicators overlap and are not causal labels. Even apparently harmless stops require scoped consent checks; do not force writes after missing or conditional approval.

**The so-called stock score is a proxy, not an unpatched rerun.** `score.py` sets reward_nograce to zero if grace writes occurred, otherwise keeps the actual reward. It does not restore the original customer continuation, remove stopcheck replacements or reevaluate every endpoint counterfactually. Report it as a sensitivity proxy; do not claim it isolates the effect of the simulator fixes.

## Failure diagnostics (automatic, not human causes)

| Automatic tag | Count among checker failures |
|---|---:|
| B_transferred_to_human | 13 |
| no_write_made | 19 |
| right_action_wrong_details | 16 |
| wrong_or_unrequested_write | 5 |
| other_check_failed | 1 |
| customer_asked_transfer | 7 |
| missing_some_writes | 4 |
| sim_stopped_after_confirm | 1 |
| run_error_or_limit | 2 |

These score.py categories use first-match rules over tool/stop/checker indicators. “Wrong details” and gold-action mismatch need trace review because later authorized customer revisions may legitimately differ from reference actions. A DB-check failure does not by itself distinguish a bad action from a task/reference mismatch; inspect expected state and recorded writes before explaining it. Failed executions, evaluation mismatches and simulator drift must remain separate.

Among this cohort, 62 runs have existing E human decisions. Of 34 checker failures in that reviewed overlap, 11 have reviewed goal completion and 4 have substantive success. This overlap is selected and cannot be extrapolated to all failures. The existing E audit is the stronger evidence for these cases; do not replace it with automatic tags.

**Concrete scoring examples:** E0006 has DB reward 1 but communicate reward 0 because the required number 23553 was not reported; Andrew judged the missing combined refund total a minor reporting issue. E0020 has ENV_ASSERTION reward 0 despite the human review accepting the successful MMS diagnostic and authorized refuel; its procedural issues were recorded separately. These show distinct rubric/endpoint discrepancies, not proof that all checker failures are false.

**Historical repeats are not a clean control:** the same cross-cut inventory contains 11 GLM/full runs at seed 301 and 11 at 302. Their recorded stop-check settings differ (blank/unknown at 301 versus True at 302), alongside the seed change. Therefore the 5/11 versus 8/11 passes cannot isolate random-seed variability or restart effects. No new experiments were run to resolve this.

## What evidence is missing

| Planned validity stratum | Planned cuts | Available same-model full, seed 311 | Missing |
|---|---:|---:|---:|
| Original A pass | 123 | 87 | 36 |
| Original A fail | 131 | 0 | 131 |

The available validity overlap covers original successes only. Therefore it cannot estimate the intended pass/fail-stratified continuation validity or use the planned sample weights to recover that population. Missing failed-A continuations must not be filled as successes/failures or silently dropped under a “validated” label.

The repository contains a 90-conversation A-rerun plan, but this checkout has no data/raw or data/full directory and no scored seed301/302-tagged original A conversations. This proves lack of local analyzable coverage, not that no such jobs ever ran on the cluster. Repeated B/full runs at other seeds, if present, are not A-from-scratch reruns. Neither from-scratch reruns nor different-cut continuations alone isolate the handoff boundary.

**No evidence of prefix loss was found in these saved messages.** This does not certify live API prompt construction, tool definitions, hidden simulator/agent state, initial DB equivalence or server revisions. A prefix match also does not establish equal random-generator state: resetting simulation at a cut can alter the subsequent user/model stream even at the same nominal seed. A deterministic replay control is needed to verify state restoration independently of new LLM behavior.

## Recommended actions

1. **Fix the interpretation now:** label slide 1 “Full-history continuation reproducibility on selected A successes.” Treat it as a separate reliability finding; stop calling it a validated upper bound or pure information-transfer loss. Keep checker pass and reviewed substantive success separate.

2. **Use the correct denominators now:** show all matched attempts for note/struct comparisons. Report each comparator’s eligibility separately; restrict omission-induced success-loss claims to successful, constraint-compliant exact comparators. Keep failed/unclear baselines for descriptive failure analysis rather than discarding them. Do not select a note/struct success subset and then present it as an unconditional format comparison.

3. **Resolve scoring ambiguity from existing traces:** reuse E decisions and the new run_diagnostics.csv; prioritize failed DB checks after apparently completed writes, customer request changes, and confirmation-stop cases. Record original-task versus final-request completion, authorization, actual writes and checker disagreement separately. Do not substitute approximate gold-action matches or assistant claims for execution evidence.

4. **Locate existing missing artifacts before scheduling runs:** ask the experiment owners for original A provenance/results, seed301/302 reruns, all validity-stratum continuations, model/serving revisions, original decoding arguments and per-condition stop/grace flags. Join by task, source conversation, cut and seed; an existing sample CSV is a plan, not execution evidence.

5. **Next experimental control, if authorized later:** execute original held-out actions against the restored environment to verify state replay without new LLM decisions; compare deterministic restored outputs/state with original recorded values. Then compare uninterrupted A, resumed same-model A/full and resumed B from the same cut with identical tools, policy, budgets, serving revisions and random/customer settings. Use both original-success and original-failure strata and multiple repeats. Log the rendered system prompt, model-call args, seed/RNG state, initial/final DB hashes and scorer components. No such experiments were launched by this diagnostic.

6. **Separate customer and agent variability in future runs:** fixed/replayed customer responses can test continuation fidelity but should be labeled a separate controlled setting; live customer runs measure end-to-end behavior. Compare both settings rather than inventing a causal explanation from one seed. A-from-scratch variability answers a broader repeatability question and is not a matched substitute for same-prefix restart controls.

## Reproduction

`python -m handoff.full_history_diagnostic --root .` uses standard-library analysis and existing code helpers only. Outputs: run_diagnostics.csv (318 traces), summary.json, first_turn_examples.json (strict first-turn examples) and input_hashes.json. Source hashes preserve traceability; original experiment files, review decisions and slides are unchanged.
