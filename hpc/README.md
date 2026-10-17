# Run the 72B experiment (one version per scenario) on Zaratan

The desktop session reached Zaratan but could not authenticate with `BatchMode=yes`. You must first complete your university login/MFA in a terminal. Do not paste credentials into chat. The university documents the [SSH/MFA login](https://webdev.zaratan.umd.edu/getting-started/connecting/) and [GPU job submission](https://hpcc.umd.edu/kb/submitting-jobs/).

The job uses `Qwen/Qwen2.5-72B-Instruct-AWQ`, matching the supplied project's quantized 72B checkpoint. Qwen publishes the [checkpoint and serving example](https://huggingface.co/Qwen/Qwen2.5-72B-Instruct-AWQ), and its [function-calling documentation](https://qwen.readthedocs.io/en/v2.5/framework/function_call.html) describes vLLM's Hermes tool parser. A full-precision 72B deployment requires different GPU capacity and is not what this job requests.

## 1. Login and check your allocation

On your Mac:

```bash
ssh gonglc@login.zaratan.umd.edu
```

On Zaratan:

```bash
sacctmgr show assoc user="$USER" format=Account,Partition,QOS
sinfo -o '%P %G %l'
mkdir -p /scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/repo
```

The supplied project used the `cmsc848n-class` allocation and an H100. The script uses that account as a starting value, the currently documented `gpu` partition, and `--gpus=h100:1`. Check these against your entitlement. Override account/partition at submission if needed. It requests 120 GB host RAM, 100 GB node-local temporary disk, 16 CPU cores, one H100 and up to 12 hours; wall-time availability/queue policy may require a shorter job. No inference runs on the login node.

## 2. Copy the project from your Mac

In a second Mac terminal:

```bash
cd /Users/lianchenggong/Desktop/848N_generative_AI_agent/handoff_message
rsync -az --exclude='.git' --exclude='.venv' --exclude='.local' \
  --exclude='work' --exclude='models' --exclude='__pycache__' \
  --exclude='.pytest_cache' --exclude='.ruff_cache' --exclude='.DS_Store' \
  --exclude='.env' ./ \
  gonglc@login.zaratan.umd.edu:/scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/repo/
```

This includes the pinned tau2-bench source/data and the cleaned dataset, but excludes Mac environments, local model files and credentials. Do not repeatedly copy local outputs over an active remote run. Use the download step below after submission.

## 3. One-time setup on Zaratan

```bash
cd /scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/repo
export PATH="$HOME/.local/bin:$PATH"
# If uv is missing, install its standalone binary:
curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$HOME/.local/bin" UV_NO_MODIFY_PATH=1 sh
uv --version
bash hpc/setup_zaratan.sh
mkdir -p logs
```

The [official standalone uv installer](https://docs.astral.sh/uv/getting-started/installation/) avoids depending on the login node's system Python/pip. If installation fails, retain its error output rather than switching models.

The setup creates separate Python 3.12 environments for the harness and server, installs project requirements and downloads the AWQ weights. It uses the supplied project's recorded compatible `vllm==0.8.5.post1` and `transformers==4.51.3` pins, not a claim that these are current releases. Disk quota, CUDA drivers and binary compatibility must be checked on your allocation. If the prior project already has a working serving environment/model cache, you can reuse it by adapting the paths; do not install vLLM on the Mac for this run.

Setup also packs the installed serving and harness packages into two tar archives under the cluster base's `runtime/`. Each GPU job creates fresh node-local virtual environments using the original interpreters, extracts those same packages, checks their archive hashes, and tests PyTorch/vLLM imports with a 120-second traceback deadline. It then stages model weights to node-local storage. Package versions and model settings remain unchanged. Python CLI entry-point scripts are not relocated; the job invokes Python modules. It binds the model endpoint to localhost on the allocated compute node, with a placeholder local API key. All customer, A, annotation and B inference uses this endpoint.

## 4. Submit

```bash
sbatch hpc/run_72b.sbatch
squeue -u "$USER"
```

If your account or partition differs:

```bash
sbatch --account=YOUR_ACCOUNT --partition=YOUR_GPU_PARTITION hpc/run_72b.sbatch
```

For a previously running job that gated B on intake denials, first use [the independent-branch upgrade](INDEPENDENT_BRANCHES.md); do not overwrite remote outputs.

The job starts the 72B server, checks its model ID, regenerates all 15 selected intakes (9 F and 6 U-only), makes verified annotations and concise full notes, executes all full B baselines, runs independent full-history A execution controls, then runs all eligible B single-item ablations. A execution failures never gate B. Source histories are regenerated rather than treated as newly generated data. It saves each result before moving to the next condition. The immutable run contract includes the actual checkpoint revision, so a changed weight snapshot cannot silently reuse old baseline results.

For a bounded pilot of at most two ablations per case (not the complete ablation study):

```bash
sbatch --export=ALL,MAX_ABLATIONS=2 hpc/run_72b.sbatch
```

To complete all remaining eligible ablations later, submit normally with `MAX_ABLATIONS` unset. No selection is made based on success. All auto-reviewed annotation limitations remain marked in the outputs.

View logs:

```bash
tail -f logs/airline72b-JOB_ID.out
tail -f logs/vllm-JOB_ID.log
```

If setup/server/model calls fail, stop at the recorded error. Do not substitute a 9B model or use a different model behind the 72B alias. Original reference mismatches and incomplete consent should be analyzed, not silently regenerated until success. The fixed six-reply intake cutoff may end with missing required information; that is recorded.

## 5. Resume and verify

Submit the same job again after a scheduler timeout. Existing inputs/annotations/executions are checked and reused; missing conditions are run. Do not edit code, config, source or a handoff mid-run: the run contract intentionally rejects mixed results. A changed experiment needs a new dataset copy and clean research/result caches.

From an active allocation with the same environment, verification needs no model server:

```bash
export PYTHONPATH="$PWD:$PWD/tau2-bench/src"
/scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/harness-env/bin/python \
  -m flight_data.verify_cluster_study
```

The job also runs verification at completion. `research/verification.json` verifies mechanical reproducibility, not every semantic constraint or final task success. Environment dependency freezes are under the cluster base; checkpoint/GPU details are in the dataset's `research/cluster_environment.json`.

## 6. Download completed outputs to your Mac

```bash
cd /Users/lianchenggong/Desktop/848N_generative_AI_agent/handoff_message
rsync -az \
  gonglc@login.zaratan.umd.edu:/scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/repo/outputs/airline_72b/ \
  outputs/airline_72b/
```

Open `outputs/airline_72b/agent_B/results.csv` for analysis and plotting. Every full/ablated B execution is a row; no per-case result Markdown is generated. Read the dataset README for metric definitions and final-success review. Empty CSVs before the remote job runs are intentional, not 0% success.

## Resource/cost interpretation

Episode duration excludes queueing, model startup, intake and annotation. Separate model/tool wall time and API token totals are recorded. The 72B server's tokenization endpoint measures handoff text length; this can remain blank if unavailable. Dollar cost requires your GPU-hour/accounting rate. H100 runs consume allocation resources; check your budget before a full single-item sweep, whose size depends on the annotation and duplicate-removal checks. Hard-enforced F cases must be analyzed separately from soft F cases.

## Recovery: empty vLLM log and imports blocked reading files under /scratch

The observed diagnostic imported PyTorch successfully but timed out in Transformers via Python `get_data`. This suggests slow shared-filesystem package reads; it does not prove that every later GPU initialization step is healthy. UMD documents the [small-file bottleneck and node-local archive approach](https://hpcc.umd.edu/software/conda/).

For an already installed cluster environment, upload only these files from the Mac project root (leave remote outputs intact):

```bash
rsync -az hpc/runtime.py hpc/setup_zaratan.sh hpc/run_72b.sbatch \
  gonglc@login.zaratan.umd.edu:/scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/repo/hpc/
```

Check the current main/server logs first. If inference has started, let the current job continue; the patch is for the next job. If the server is still stuck before loading and logs show no progress, cancel that specific job before packaging so it no longer consumes an idle GPU allocation. On Zaratan, package existing environments without reinstalling packages or redownloading weights:

```bash
cd /scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/repo
/scratch/zt1/project/cmsc848n/user/gonglc/handoff_72b/vllm-env/bin/python \
  -u hpc/runtime.py pack
mkdir -p logs
sbatch --partition=gpu-h100 hpc/run_72b.sbatch
```

Watch the new job ID, not the cancelled job's log. The main log should show archive verification/extraction, `PyTorch OK`/version-path messages and vLLM import messages before weight staging and server startup. A failure in the import probe ends that attempt with evidence rather than silently polling a dead endpoint. Real GPU startup still requires verification on Zaratan.
