# Airline handoff: Qwen2.5-72B study: one version per scenario

The active dataset is [outputs/airline_72b](outputs/airline_72b/README.md). Read that README for every file, annotation definition, result column and ablation rule. [hpc/README.md](hpc/README.md) contains the Zaratan login, setup, submission, resume and download instructions.

This workflow uses **Qwen/Qwen2.5-72B-Instruct-AWQ** for the customer simulator, read-only Agent A, annotations, and executing Agent B. AWQ is the quantized 72B checkpoint used by the supplied cluster setup. It does not use the local Qwen3.5-9B model. Agent A gathers information using read tools during intake. At the customer cutoff, two independent branches start from the same database: A continues with the full history and execution tools; B executes from the handoff note. B is the primary experiment. A is the execution comparison, and its outcome does not gate B. Neither branch receives new customer replies.

The active dataset keeps **15 scenarios: 9 F versions and 6 U-only versions**. A scenario is an original task plus its information target (for example `35__always_insure_aarav`). Where both F and U histories were supplied, F is retained; otherwise U is retained. Different scenarios sharing an original task are kept. There is one canonical JSON conversation per scenario, with no duplicate TXT history copy. Old model results and pilot datasets remain outside the active output in the recovery archive. The imported 72B histories are inputs, not new generations; `--regenerate-intake` replaces them with actual cluster runs.

## Current status

The user has started 72B generation on Zaratan. This local copy has not downloaded the remote results. The independent-branch correction still needs deployment; follow [the controlled restart guide](hpc/INDEPENDENT_BRANCHES.md) to preserve generated intakes and archive previous-protocol executions. Empty results CSVs mean **not run**, not zero success. Run the job in the cluster guide to regenerate A, annotate current database-backed facts, build full notes, run the full B conditions, run the independent A execution controls, then run eligible B single-item ablations.

## Local checks (no model inference)

With the existing Python environment:

```bash
PYTHONPATH=tau2-bench/src tau2-bench/.venv/bin/python -m pytest -q tests/test_cluster_study.py
PYTHONPATH=tau2-bench/src tau2-bench/.venv/bin/python -m flight_data.cluster_study --help
```

`flight_data/cluster_client.py` provides explicit 72B transport; `cluster_study.py` runs the experiment and CSVs; `item_notes.py` verifies facts, renders concise sections and plans removals; `verify_cluster_study.py` replays saved runs. Earlier modules remain as library/compatibility code, not current entry points. Historical guides remain under docs/ as references; use the current dataset and cluster READMEs for this study.
