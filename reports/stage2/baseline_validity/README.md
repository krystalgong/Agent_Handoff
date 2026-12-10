# Stage 2 baseline validity inventory

Analysis seeds: 311. No experiments were rerun. All judgments remain pending; checker passes are diagnostic only.

- Full-context B runs: 1343; checker passes: 884.
- Same-model full-context runs: 394; checker passes: 315.
- Unique tasks across full-context runs: 110.
- Configuration-separated cut/receiver units: 1343; units passing a minimum-three-distinct-seed screen: 0.
- Source A checker results: {'1.0': 1343}. This source selection does not establish failure-inclusive pipeline validity.
- Existing E-sheet nonblank human labels: 0; this utility does not import or adjudicate votes. All generated review statuses stay pending.
- Historical full runs excluded from this seed scope: 26.

## Interpretation and next action

The current analyzer's >=2/3 rule can admit one successful run; it is not a minimum-three-repeat test or human confirmation. This inventory separates protocol flags and seeds and does not change existing scorer outputs. Even repeated checker success would still require semantic validation. Sample coverage is membership overlap, not proof of the study under which a run was launched.

Review the ten packets in `work/analysis/baseline_validity/review_batch/` independently using the assigned sheets. They contain five checker passes and five failures across distinct tasks, selected from existing E assignments. The owner key is separate: do not give it to reviewers before judgments. Existing E text headers expose rewards and some bundled tool responses are truncated; these fresh packets render complete saved conversational evidence without checker metadata. The underlying record itself may still lack full initial/final DB snapshots.

After calibration: reconcile disagreements, freeze a rubric, human-adjudicate all same-model baseline units used in outcome analysis, and expand failure-inclusive coverage. Only then create the eligibility table. Do not estimate population checker error from the balanced calibration batch or present this inventory as validation.

## Reproduction

`python -m handoff.baseline_validity --root .`

Run on the cluster login node; Python standard library only, no GPU or model service required. Use `--seeds` only for explicitly comparable, prespecified repetitions. Tests: `python -m unittest discover -s tests -p test_baseline_validity.py`.
