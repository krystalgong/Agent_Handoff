# Resume with independent A and B execution

## Correct experimental design

The shared intake is read-only: A talks with the customer and uses lookup tools. At the same real customer cutoff, the customer leaves and two separate executions start from identical database states:

- **B, the primary experiment:** executes from the structured handoff note, with all airline tools.
- **A, the comparison:** continues with the complete intake history and all airline tools.

A blocked action during intake is an attempt that never executed. Preserve its actual denial; do not count it as a booking change or skip B because of it. A comparison failure also cannot prevent B. B full runs are scheduled before A controls, then eligible B ablations run. A and B outcomes remain independent.

A valid customer boundary and replayable unchanged intake database are still required. Missing consent can cause either branch to report blocked; a final response or successful tool call is not necessarily task success.

## Upgrade the existing job without losing its generated intake

This is a controlled protocol change: execution prompts now explicitly end the intake restrictions, and an A execution comparison is added. Previous executions cannot be mixed with these new executions. The upgrade archives all old execution traces and calls regardless of their outcomes; it retains exact generated intake JSON, intake model calls, annotations and extraction caches. It does not regenerate or success-select completed intakes. Missing intakes are generated normally when resumed.

The migration checks frozen configuration, source files and checkpoint revision, verifies that the recorded Slurm job has stopped, and takes the runner's exclusive dataset lock. Changed frozen inputs cause refusal before any archive operation. It records preserved history hashes and the archive path in `research/upgrade_independent_branches.json`.

### 1. Stop the old job on Zaratan

For the job discussed in this session:

```bash
scancel 23335337
squeue -j 23335337
```

Wait until no active job is listed. If it already finished, proceed. This cancels the old pipeline job and its server; saved intake JSON remains on scratch. An in-progress unsaved conversation may need to start again. Do not upload code while the old job is running.

### 2. Upload only the five corrected modules from your Mac

Use a separate **Mac terminal**, not the Zaratan shell:

```bash
cd /Users/lianchenggong/Desktop/848N_generative_AI_agent/handoff_message
rsync -az --backup \
  --backup-dir=/scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/handoff_archives/code_before_independent_v1 \
  flight_data/cluster_study.py \
  flight_data/state_workflow.py \
  flight_data/item_notes.py \
  flight_data/verify_cluster_study.py \
  flight_data/upgrade_branches.py \
  gonglc@login.zaratan.umd.edu:/scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/repo/flight_data/
```

Complete MFA normally. This copies code only and backs up overwritten source. Do not upload the local `outputs/` directory over the cluster run. Keep the working remote batch script and installed environments for this correction; newer local runtime-staging changes are a separate startup improvement.

### 3. Migrate the saved run and resubmit on Zaratan

```bash
cd /scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/repo
export PYTHONPATH="$PWD:$PWD/tau2-bench/src"
/scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/harness-env/bin/python \
  -m flight_data.upgrade_branches
```

Expect `Upgrade complete. Intake histories preserved; old executions archived at ...`. If it refuses because a job is active or frozen inputs changed, retain the error and resolve that issue before resubmitting. Do not manually delete the run contract to bypass validation.

After a successful upgrade:

```bash
sbatch --partition=gpu-h100 hpc/run_72b.sbatch
squeue -u "$USER"
```

Use the new job ID to follow `logs/airline72b-NEW_JOB_ID.out`. Server startup is required again; the existing downloaded model and environments are reused. The old batch script already calls the runner first with `--baseline-only`, then with ablations, so no batch-script edit or dependency reinstall is needed.

For a valid saved cutoff with a denied attempt, the corrected log says:

```text
<case>: intake denials preserved; B will continue
<case> full: goal=... violation=... reference=... seconds=...
...
<case> A full_history: goal=... status=... (independent of B)
```

A denied attempt is no longer a reason for `no B run`. An actual invalid cutoff is separately reported and retained for audit.

## Where to inspect results

| File | Meaning |
|---|---|
| `agent_A/conversations/<case>.json` | Shared actual intake history and tool responses. |
| `agent_A/intake.csv` | Read-only gathering time, tokens, reads and denied attempts. |
| `agent_A/results.csv` | A full-history execution comparison, `condition=full_history`. |
| `agent_B/results.csv` | Primary full-handoff and ablated execution results. |
| `research/a_control/<case>.json` | Actual A execution trace and database hashes. |
| `research/traces/<case>/<condition>.json` | Actual B execution trace and database hashes. |

Compare A `full_history` with B `full` on the same conversation. Both execution CSVs use the same outcome/time/token columns where applicable. A note length and B ablation deltas are blank for A. Model token totals count actual API-reported usage; shared intake cost is separate. Dollar-price lookup is disabled by the updated runner; optional upstream cost metadata is null. Time and API-reported token counts remain recorded. Historical unmapped-model pricing errors were not generation failures or measured GPU costs.

`status=final_response` means the agent stopped. `goal_after` is the supplied narrow goal check; `native_reference_match` is a separate native reference diagnostic. Neither is certified final success. `validated_task_success` remains blank until human review of the actual outcome, all customer conditions and applicable policy. See the dataset README for the full metric dictionary.

## Local verification of this correction

The local regression suite passes: **72 passed, 5 skipped** for the independent-branch correction (historical-artifact-dependent tests). Tests cover exact denial replay without executing a write, full-history A initialization with the last customer turn exactly once, real B database execution despite an A error, and safe migration/refusal guards. These tests do not claim that updated 72B cluster executions have already run or succeeded.
